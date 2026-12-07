"""Auditoria funcional: exercita TODAS as funcionalidades da API com
dados reais e valida o resultado de cada uma.

Para cada caso: cria fixtures proprias, chama o endpoint (contrato async
via post_sync do tests/) e valida o efeito colateral no disco.
"""
import hashlib
import os
import shutil
import sys
import tempfile
from pathlib import Path

# --- setup: backend + helpers da suite ---
ROOT = str(Path(__file__).resolve().parent.parent)
os.environ["CREMEPE_LOG_DIR"] = tempfile.mkdtemp(prefix="audit-log-")
# Diário de undo isolado (ver backend/utils/journal.py): sem isto as
# operações destrutivas da auditoria escreveriam — e o caso undo-last
# apagaria — no diário REAL do usuário em LOCALAPPDATA.
os.environ["CREMEPE_JOURNAL_DIR"] = tempfile.mkdtemp(prefix="audit-journal-")
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, os.path.join(ROOT, "tests"))

from app import app  # noqa: E402
from helpers import post_sync  # noqa: E402

app.config["TESTING"] = True
client = app.test_client()

# ---------------------------------------------------------------- fixtures
WS = Path(tempfile.mkdtemp(prefix="audit-ws-"))

# --- arquivos para operações de arquivo ---
FILES_A = WS / "files_a"          # origem de coleta/rename/organize
FILES_B = WS / "files_b"          # destino de coleta
DST = WS / "dst"
(FILES_A / "sub").mkdir(parents=True)
FILES_B.mkdir()
DST.mkdir()
(FILES_A / "nota1.txt").write_text("conteudo do arquivo um", encoding="utf-8")
(FILES_A / "nota2.txt").write_text("conteudo do arquivo dois", encoding="utf-8")
(FILES_A / "sub" / "interno.txt").write_text("interno", encoding="utf-8")

# --- PDFs (pikepdf) ---
import pikepdf  # noqa: E402

PDF_DIR = WS / "pdfs"
PDF_DIR.mkdir()


def make_pdf(name, pages):
    p = PDF_DIR / name
    with pikepdf.new() as pdf:
        for _ in range(pages):
            pdf.add_blank_page()
        pdf.save(str(p))
    return p


PDF_A = make_pdf("a.pdf", 3)
PDF_B = make_pdf("b.pdf", 2)
PDF_C = make_pdf("c.pdf", 4)
PDF_DIR_MANY = WS / "pdf_many"
PDF_DIR_MANY.mkdir()
for i in range(3):
    make_pdf(f"m{i}.pdf", 2)
    shutil.copy(PDF_DIR / f"m{i}.pdf", PDF_DIR_MANY / f"m{i}.pdf")

# --- imagens (Pillow) ---
from PIL import Image  # noqa: E402

IMG_DIR = WS / "imgs"
IMG_DIR.mkdir()
IMG1 = IMG_DIR / "img1.png"
IMG2 = IMG_DIR / "img2.png"
Image.new("RGB", (60, 80), (200, 30, 30)).save(IMG1)
Image.new("RGB", (60, 80), (30, 200, 30)).save(IMG2)

# --- DOCX (python-docx) ---
from docx import Document  # noqa: E402

DOC_DIR = WS / "docs"
DOC_DIR.mkdir()


def make_docx(name, text):
    p = DOC_DIR / name
    d = Document()
    d.add_paragraph(text)
    d.save(str(p))
    return p


DOC1 = make_docx("doc1.docx", "Paragrafo inicial do documento um.\nSegunda linha.")
DOC2 = make_docx("doc2.docx", "Conteudo totalmente diferente do doc dois.")

# --- XLSX (openpyxl) ---
import openpyxl  # noqa: E402

XL_DIR = WS / "xlsx"
XL_DIR.mkdir()


def make_xlsx(name, rows):
    p = XL_DIR / name
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Dados"
    for row in rows:
        ws.append(row)
    wb.save(str(p))
    return p


XL1 = make_xlsx("planilha1.xlsx", [["nome", "valor"], ["alpha", 10], ["beta", 20]])
XL2 = make_xlsx("planilha2.xlsx", [["nome", "valor"], ["gamma", 30], ["delta", 40]])

# --- arquivo binário p/ split+merge de arquivos ---
BIG = WS / "grande.bin"
BIG.write_bytes(os.urandom(2_500_000))  # ~2.5 MB
BIG_SHA = hashlib.sha256(BIG.read_bytes()).hexdigest()


# ---------------------------------------------------------------- runner
results = []


class Pulado(Exception):
    """Caso não aplicável neste ambiente (ex.: MS Word ausente).

    Não é falha: o recurso existe no produto, só não pode ser exercitado
    aqui. watermark/filepath exigem o Word COM, que a CI não instala.
    """


def case(name, fn):
    try:
        fn()
        results.append((name, True, ""))
        print(f"[OK ] {name}")
    except Pulado as exc:
        results.append((name, None, str(exc)[:200]))
        print(f"[SKIP] {name} -> {exc}")
    except Exception as e:  # noqa: BLE001
        results.append((name, False, str(e)[:200]))
        print(f"[FAIL] {name} -> {e}")


def expect(cond, msg="condicao falsa"):
    if not cond:
        raise AssertionError(msg)


def ok_body(r, *need_keys):
    expect(r.status_code == 200, f"status={r.status_code} body={r.get_json()}")
    body = r.get_json()
    expect(body.get("success") is True, f"success!=True: {body}")
    for k in need_keys:
        expect(k in body, f"chave '{k}' ausente: {body}")
    return body


# ================================================================ ARQUIVOS
def t_preview():
    r = post_sync(client, "/api/files/preview", json={"src_dirs": [str(FILES_A)]})
    body = ok_body(r, "files")
    expect(len(body["files"]) >= 3, f"esperava >=3 arquivos, veio {body['files']}")

def t_collect_copy():
    r = post_sync(client, "/api/files/collect", json={
        "src_dirs": [str(FILES_A)], "dst_dir": str(DST), "copy": True,
    })
    ok_body(r, "processed_count")
    moved = list(DST.glob("*.txt"))
    expect(len(moved) >= 2, f"dst sem arquivos: {moved}")
    # origem preservada (copy=True)
    expect((FILES_A / "nota1.txt").exists(), "copy apagou a origem!")

def t_list():
    r = post_sync(client, "/api/files/list", json={"dir": str(FILES_A)})
    body = ok_body(r, "files")
    expect("nota1.txt" in body["files"], f"list: {body['files']}")

RENAME_DIR = WS / "rename"

def t_rename_preview():
    RENAME_DIR.mkdir(exist_ok=True)
    (RENAME_DIR / "velho.txt").write_text("x", encoding="utf-8")
    r = post_sync(client, "/api/files/rename-preview", json={
        "file_paths": [str(RENAME_DIR / "velho.txt")], "prefix": "novo_",
    })
    body = ok_body(r, "preview")
    expect("novo_" in str(body["preview"]), f"preview: {body['preview']}")
    expect((RENAME_DIR / "velho.txt").exists(), "preview renomeou de verdade!")

def t_rename():
    r = post_sync(client, "/api/files/rename", json={
        "file_paths": [str(RENAME_DIR / "velho.txt")], "prefix": "novo_",
    })
    ok_body(r, "renamed_count")
    # rename em lote numera: prefix + start_number (1) -> novo_0001.txt
    expect((RENAME_DIR / "novo_0001.txt").exists(),
           f"arquivo nao renomeado: {list(RENAME_DIR.iterdir())}")

def t_undo():
    # Desfaz a operação pendente mais recente — a do caso acima.
    # Precisa restaurar de VERDADE no disco, não só responder 200.
    r = post_sync(client, "/api/files/undo-last", json={})
    body = ok_body(r, "restaurados", "total")
    expect(body["ok"] is True, f"undo nao completou: {body}")
    expect(body["restaurados"] >= 1, f"nada restaurado: {body}")
    expect((RENAME_DIR / "velho.txt").exists(),
           f"nome original nao voltou: {list(RENAME_DIR.iterdir())}")
    expect(not (RENAME_DIR / "novo_0001.txt").exists(),
           "undo deixou o nome novo para tras")

    # Sem operação pendente: responde ok=False (nunca apaga por engano)
    r2 = post_sync(client, "/api/files/undo-last", json={})
    body2 = ok_body(r2, "restaurados")
    expect(body2["ok"] is False, f"esperava ok=False sem pendencia: {body2}")

DUP_DIR = WS / "dup"

def t_duplicates():
    DUP_DIR.mkdir(exist_ok=True)
    (DUP_DIR / "copia1.pdf").write_bytes(PDF_A.read_bytes())
    (DUP_DIR / "copia2.pdf").write_bytes(PDF_A.read_bytes())
    (DUP_DIR / "unico.pdf").write_bytes(PDF_B.read_bytes())
    r = post_sync(client, "/api/files/duplicates", json={
        "dir": str(DUP_DIR), "match_by": "hash", "recursive": False,
    })
    body = ok_body(r, "groups", "total_groups")
    expect(body["total_groups"] >= 1, f"nenhum grupo: {body}")
    expect(body["groups"][0]["count"] == 2, f"grupo != 2: {body['groups']}")

def t_duplicates_remove():
    # o contrato e: paths como os retornados por find_duplicates (absolutos)
    files = sorted(str(p) for p in DUP_DIR.glob("*.pdf"))
    r = post_sync(client, "/api/files/duplicates/remove", json={
        "groups": [files], "action": "delete",
    })
    ok_body(r, "removed_count")
    # restou1 (o grupo tem2; remove so os duplicados)
    remain = list(DUP_DIR.glob("*.pdf"))
    expect(len(remain) == 1, f"restaram {remain}")

ORG_DIR = WS / "org"

def t_organize_preview():
    ORG_DIR.mkdir(exist_ok=True)
    (ORG_DIR / "foto.png").write_bytes(b"png")
    (ORG_DIR / "texto.txt").write_text("t", encoding="utf-8")
    r = post_sync(client, "/api/files/organize/preview", json={"dir": str(ORG_DIR)})
    body = ok_body(r, "preview")
    expect(body["preview"], "preview vazio")

def t_organize():
    r = post_sync(client, "/api/files/organize", json={"dir": str(ORG_DIR)})
    ok_body(r, "processed_count")
    expect((ORG_DIR / "png").exists() or (ORG_DIR / "PNG").exists(),
           f"pastas nao criadas: {list(ORG_DIR.iterdir())}")

RBC_DIR = WS / "rbc"

def t_rename_by_content_preview():
    RBC_DIR.mkdir(exist_ok=True)
    (RBC_DIR / "relatorio.txt").write_text("relatorio", encoding="utf-8")
    r = post_sync(client, "/api/files/rename-by-content/preview", json={
        "dir": str(RBC_DIR), "pattern": "auto",
    })
    ok_body(r)

def t_rename_by_content():
    r = post_sync(client, "/api/files/rename-by-content", json={
        "dir": str(RBC_DIR), "pattern": "auto",
    })
    ok_body(r)

ATTR_DIR = WS / "attr"

def t_attributes():
    ATTR_DIR.mkdir(exist_ok=True)
    alvo = ATTR_DIR / "protegido.txt"
    alvo.write_text("x", encoding="utf-8")
    r = post_sync(client, "/api/files/attributes", json={
        "dir": str(ATTR_DIR), "readonly": True,
    })
    ok_body(r, "processed_count")
    import stat as st
    mode = alvo.stat().st_mode
    expect(not (mode & st.S_IWRITE), "arquivo nao ficou readonly")
    # restaura para nao travar a limpeza
    alvo.chmod(0o666)

def t_report():
    out = WS / "relatorio.txt"
    r = post_sync(client, "/api/files/report", json={
        "dir": str(FILES_A), "recursive": True, "format": "txt",
        "output_path": str(out),
    })
    ok_body(r)
    expect(out.exists(), "arquivo de relatorio nao criado")
    expect(out.stat().st_size > 0, "relatorio vazio")

CMP_SRC = WS / "cmp_src"
CMP_TGT = WS / "cmp_tgt"

def t_compare():
    CMP_SRC.mkdir(exist_ok=True)
    CMP_TGT.mkdir(exist_ok=True)
    (CMP_SRC / "comum.txt").write_text("1", encoding="utf-8")
    (CMP_SRC / "so_fonte.txt").write_text("2", encoding="utf-8")
    (CMP_TGT / "comum.txt").write_text("1", encoding="utf-8")
    r = post_sync(client, "/api/files/compare", json={
        "source_dir": str(CMP_SRC), "target_dir": str(CMP_TGT),
        "recursive": False,
    })
    body = ok_body(r, "only_in_source")
    expect("so_fonte.txt" in body["only_in_source"],
           f"only_in_source: {body['only_in_source']}")

def t_sync():
    r = post_sync(client, "/api/files/sync", json={
        "source_dir": str(CMP_SRC), "target_dir": str(CMP_TGT),
        "recursive": False, "action": "copy_to_target",
    })
    ok_body(r, "copied")
    expect((CMP_TGT / "so_fonte.txt").exists(), "sync nao copiou")

ZIP_PATH = WS / "arquivo.zip"

def t_compress():
    r = post_sync(client, "/api/files/compress", json={
        "source_paths": [str(FILES_A / "nota1.txt")],
        "output_path": str(ZIP_PATH),
    })
    ok_body(r, "output_path")
    expect(ZIP_PATH.exists(), "zip nao criado")

EXTRACT_DIR = WS / "extraido"

def t_extract():
    r = post_sync(client, "/api/files/extract", json={
        "archive_path": str(ZIP_PATH), "extract_dir": str(EXTRACT_DIR),
    })
    ok_body(r, "extract_dir")
    got = list(EXTRACT_DIR.rglob("*.txt"))
    expect(got, "nada extraido")

def t_split_file():
    outdir = WS / "partes_bin"
    r = post_sync(client, "/api/files/split", json={
        "file_path": str(BIG), "output_dir": str(outdir),
        "part_size_mb": 1,
    })
    body = ok_body(r)
    parts = list(outdir.glob("*.part*"))
    expect(len(parts) >= 3, f"esperava >=3 partes, veio {len(parts)}")
    total = sum(p.stat().st_size for p in parts)
    expect(total == BIG.stat().st_size, f"soma das partes {total} != original")

MERGED = WS / "remontado.bin"

def t_merge_parts():
    outdir = WS / "partes_bin"
    parts = sorted(str(p) for p in outdir.glob("*.part*"))
    r = post_sync(client, "/api/files/merge", json={
        "parts_list": parts, "output_path": str(MERGED),
    })
    ok_body(r)
    expect(MERGED.exists(), "arquivo remontado nao criado")
    sha = hashlib.sha256(MERGED.read_bytes()).hexdigest()
    expect(sha == BIG_SHA, "hash do remontado difere do original")

# ==================================================================== PDF
def t_pdf_merge():
    out = WS / "merged.pdf"
    r = post_sync(client, "/api/pdf/merge", json={
        "pdf_paths": [str(PDF_A), str(PDF_B)], "output_path": str(out),
    })
    ok_body(r, "output_path")
    from PyPDF2 import PdfReader
    expect(len(PdfReader(str(out)).pages) == 5, "paginas != 5")

def t_pdf_merge_by_size():
    dest = WS / "pdf_by_size"
    r = post_sync(client, "/api/pdf/merge-by-size", json={
        "source_dir": str(PDF_DIR_MANY), "dest_dir": str(dest),
        "max_size_mb": 0.001,  # minimo: cada pdf vira grupo proprio
    })
    ok_body(r)
    expect(list(dest.glob("*.pdf")), "nenhum pdf gerado")

def t_pdf_split_custom():
    out = WS / "split_custom"
    r = post_sync(client, "/api/pdf/split-custom", json={
        "pdf_path": str(PDF_A), "output_dir": str(out),
        "intervals_str": "1-2, 3-3",
    })
    ok_body(r, "total_files")
    from PyPDF2 import PdfReader
    files = list(out.glob("*.pdf"))
    expect(len(files) == 2, f"esperava 2 arquivos, veio {len(files)}")

def t_pdf_split_fixed():
    out = WS / "split_fixed"
    r = post_sync(client, "/api/pdf/split-fixed", json={
        "pdf_path": str(PDF_C), "output_dir": str(out),
        "pages_per_file": 2,
    })
    ok_body(r, "total_files")
    from PyPDF2 import PdfReader
    files = sorted(out.glob("*.pdf"))
    expect(len(files) == 2, f"esperava 2 partes, veio {len(files)}")
    expect(len(PdfReader(str(files[0])).pages) == 2, "parte com paginas erradas")

def t_pdf_split_by_size():
    out = WS / "split_size"
    r = post_sync(client, "/api/pdf/split-by-size", json={
        "pdf_path": str(PDF_C), "output_dir": str(out),
        "max_size_mb": 0.0001,  # minimo: quebra por pagina
    })
    ok_body(r, "total_files")
    expect(list(out.glob("*.pdf")), "nenhuma parte gerada")

def t_pdf_extract_all():
    out = WS / "extract_all"
    r = post_sync(client, "/api/pdf/extract-all-pages", json={
        "pdf_path": str(PDF_A), "output_dir": str(out),
    })
    ok_body(r)
    expect(len(list(out.glob("*.pdf"))) == 3, "esperava 3 paginas soltas")

def t_pdf_extract_selected():
    out = WS / "extract_sel"
    r = post_sync(client, "/api/pdf/extract-selected-pages", json={
        "pdf_path": str(PDF_C), "output_dir": str(out),
        "pages_selection": "1,3",
    })
    ok_body(r, "total_files")
    expect(list(out.glob("*.pdf")), "nada extraido")

def t_pdf_remove_pages():
    out = WS / "menos.pdf"
    r = post_sync(client, "/api/pdf/remove-pages", json={
        "pdf_path": str(PDF_C), "output_path": str(out),
        "pages_to_remove_str": "2",
    })
    ok_body(r)
    from PyPDF2 import PdfReader
    expect(len(PdfReader(str(out)).pages) == 3, "esperava 3 paginas (4-1)")

def t_pdf_reorder():
    out = WS / "reord.pdf"
    r = post_sync(client, "/api/pdf/reorder-pages", json={
        "pdf_path": str(PDF_C), "output_path": str(out),
        "new_order_str": "4,3,2,1",
    })
    ok_body(r)
    from PyPDF2 import PdfReader
    expect(len(PdfReader(str(out)).pages) == 4, "paginas != 4")

def t_pdf_page_numbers():
    out = WS / "numerado.pdf"
    r = post_sync(client, "/api/pdf/add-page-numbers", json={
        "input_path": str(PDF_A), "output_path": str(out),
    })
    ok_body(r)
    expect(out.exists(), "pdf numerado nao criado")

def t_pdf_to_word():
    out = WS / "de_pdf.docx"
    r = post_sync(client, "/api/pdf/convert-to-word", json={
        "pdf_path": str(PDF_A), "output_path": str(out),
    })
    ok_body(r)
    expect(out.exists(), "docx nao criado")
    expect(out.stat().st_size > 0, "docx vazio")

def t_images_to_pdf():
    out = WS / "imgs.pdf"
    r = post_sync(client, "/api/pdf/convert-images-to-pdf", json={
        "image_paths": [str(IMG1), str(IMG2)], "output_path": str(out),
        "combine": True,
    })
    ok_body(r)
    from PyPDF2 import PdfReader
    expect(len(PdfReader(str(out)).pages) == 2, "esperava 2 paginas de imagem")

def t_pdf_to_images():
    out = WS / "pngs"
    r = post_sync(client, "/api/pdf/convert-pdf-to-images", json={
        "pdf_paths": [str(PDF_B)], "output_dir": str(out),
        "image_format": "png",
    })
    ok_body(r)
    expect(len(list(out.glob("*.png"))) == 2, "esperava 2 pngs")

def t_pdf_compress():
    out = WS / "comprimido.pdf"
    r = post_sync(client, "/api/pdf/compress", json={
        "input_path": str(PDF_C), "output_path": str(out),
        "compression_level": "low",
    })
    ok_body(r)
    expect(out.exists(), "pdf comprimido nao criado")

def t_pdf_validate():
    r = post_sync(client, "/api/pdf/validate", json={"pdf_path": str(PDF_A)})
    ok_body(r)
    body = r.get_json()
    expect(body.get("valid") is True, "pdf integro deveria ser valido")
    expect(len(body.get("checks", [])) >= 6, "esperava checks de validacao")
    expect(body.get("stats", {}).get("pages", 0) >= 1, "esperava paginas")

def t_pdf_protect():
    out = WS / "protegido.pdf"
    r = post_sync(client, "/api/pdf/protect-password", json={
        "input_path": str(PDF_A), "output_path": str(out),
        "password": "segredo123",
    })
    ok_body(r)
    expect(out.exists(), "pdf protegido nao criado")
    # confirma que a senha funciona
    import pikepdf as pk
    try:
        pk.open(str(out), password="segredo123")
        encrypted_ok = True
    except Exception:
        encrypted_ok = False
    expect(encrypted_ok, "senha nao aplicada")

def t_pdf_unprotect():
    out = WS / "liberado.pdf"
    r = post_sync(client, "/api/pdf/remove-password", json={
        "input_path": str(WS / "protegido.pdf"), "output_path": str(out),
        "password": "segredo123",
    })
    ok_body(r)
    expect(out.exists(), "pdf liberado nao criado")

# =================================================================== WORD
def t_word_merge():
    out = WS / "juntado.docx"
    r = post_sync(client, "/api/word/merge", json={
        "docx_paths": [str(DOC1), str(DOC2)], "output_path": str(out),
    })
    ok_body(r, "output_path")
    d = Document(str(out))
    texts = "\n".join(p.text for p in d.paragraphs)
    expect("documento um" in texts and "doc dois" in texts,
           f"conteudo faltando: {texts!r}")

def t_word_convert():
    out = WS / "doc.txt"
    r = post_sync(client, "/api/word/convert", json={
        "input_path": str(DOC1), "output_path": str(out),
        "output_format": "txt",
    })
    # se falhar, o erro dira se e falta de Word (COM) - registrado
    ok_body(r)
    expect(out.exists() and out.stat().st_size > 0, "txt nao gerado")

def t_word_compare():
    r = post_sync(client, "/api/word/compare", json={
        "doc1_path": str(DOC1), "doc2_path": str(DOC2),
    })
    ok_body(r)

def t_word_extract_images():
    # docx COM imagem real ( Pillow + add_picture ); doc sem imagens
    # agora responde 400 "Nenhuma imagem encontrada" — comportamento
    # correto: antes o "thumbnail" do pacote era extraido como imagem
    from PIL import Image
    from docx import Document

    png = WS / "audit_fig.png"
    Image.new("RGB", (50, 50), (10, 10, 200)).save(png)
    docx_img = DOC_DIR / "com_imagem.docx"
    d = Document()
    d.add_paragraph("com imagem")
    d.add_picture(str(png))
    d.save(str(docx_img))

    r = post_sync(client, "/api/word/extract-images", json={
        "input_path": str(docx_img), "output_dir": str(WS / "doc_imgs"),
    })
    body = ok_body(r, "count")
    expect(body["count"] == 1, f"esperava1 imagem real, veio {body}")

def _exige_word():
    """Levanta Pulado se o MS Word (COM) não estiver instalado."""
    try:
        import win32com.client
    except ImportError as exc:
        raise Pulado(f"pywin32 ausente: {exc}") from exc
    try:
        w = win32com.client.Dispatch("Word.Application")
        w.Quit()
    except Exception as exc:  # noqa: BLE001
        raise Pulado(f"MS Word (COM) indisponivel: {exc}") from exc


def t_word_watermark():
    _exige_word()
    out = WS / "marcado.docx"
    r = post_sync(client, "/api/word/watermark", json={
        "input_path": str(DOC1), "output_path": str(out),
        "content_type": "text", "text": "CONFIDENCIAL",
    })
    ok_body(r)
    expect(out.exists(), "docx marcado nao criado")

def t_word_watermark_preview():
    r = post_sync(client, "/api/word/watermark/preview", json={})
    ok_body(r)

def t_word_filepath():
    _exige_word()
    out = WS / "com_caminho.docx"
    r = post_sync(client, "/api/word/filepath", json={
        "input_path": str(DOC1), "output_path": str(out),
    })
    ok_body(r)
    expect(out.exists(), "docx com caminho nao criado")

# ================================================================= EXCEL
def t_excel_convert_batch():
    r = post_sync(client, "/api/excel/convert-batch", json={
        "source_dir": str(XL_DIR), "dest_dir": str(WS / "csv_out"),
        "input_format": "xlsx", "output_format": "csv",
    })
    ok_body(r, "processed")
    expect(len(list((WS / "csv_out").glob("*.csv"))) == 2,
           "esperava 2 csvs")

def t_excel_merge_all():
    out = WS / "mescladas.xlsx"
    r = post_sync(client, "/api/excel/merge-all", json={
        "source_dir": str(XL_DIR), "dest_file": str(out),
        "mode": "sheets",
    })
    ok_body(r)
    expect(out.exists(), "xlsx mesclado nao criado")
    wb = openpyxl.load_workbook(str(out))
    expect(len(wb.sheetnames) >= 2, f"abas: {wb.sheetnames}")

def t_excel_extract_cells():
    out = WS / "celulas.csv"
    r = post_sync(client, "/api/excel/extract-cells", json={
        "source_dir": str(XL_DIR),
        "fields": [
            {"name": "nome", "source": "A1"},
            {"name": "valor", "source": "B1"},
        ],
        "output_file": str(out),
    })
    ok_body(r)

def t_excel_split_by_column():
    r = post_sync(client, "/api/excel/split-by-column", json={
        "input_file": str(XL1), "output_dir": str(WS / "split_col"),
        "column": "nome",
    })
    ok_body(r)
    expect(list((WS / "split_col").glob("*")), "nenhum arquivo gerado")

def t_excel_split_sheets():
    r = post_sync(client, "/api/excel/split-sheets", json={
        "input_file": str(XL1), "output_dir": str(WS / "split_aba"),
    })
    ok_body(r)
    expect(list((WS / "split_aba").glob("*")), "nenhum arquivo gerado")

# ================================================================== RUNNER
CASES = [
    ("files/preview", t_preview),
    ("files/collect (copy)", t_collect_copy),
    ("files/list", t_list),
    ("files/rename-preview", t_rename_preview),
    ("files/rename", t_rename),
    ("files/undo-last", t_undo),
    ("files/duplicates (hash)", t_duplicates),
    ("files/duplicates/remove", t_duplicates_remove),
    ("files/organize/preview", t_organize_preview),
    ("files/organize", t_organize),
    ("files/rename-by-content/preview", t_rename_by_content_preview),
    ("files/rename-by-content", t_rename_by_content),
    ("files/attributes (readonly)", t_attributes),
    ("files/report (txt)", t_report),
    ("files/compare", t_compare),
    ("files/sync (copy_to_target)", t_sync),
    ("files/compress (zip)", t_compress),
    ("files/extract", t_extract),
    ("files/split (partes)", t_split_file),
    ("files/merge (remonta)", t_merge_parts),
    ("pdf/merge", t_pdf_merge),
    ("pdf/merge-by-size", t_pdf_merge_by_size),
    ("pdf/split-custom", t_pdf_split_custom),
    ("pdf/split-fixed", t_pdf_split_fixed),
    ("pdf/split-by-size", t_pdf_split_by_size),
    ("pdf/extract-all-pages", t_pdf_extract_all),
    ("pdf/extract-selected-pages", t_pdf_extract_selected),
    ("pdf/remove-pages", t_pdf_remove_pages),
    ("pdf/reorder-pages", t_pdf_reorder),
    ("pdf/add-page-numbers", t_pdf_page_numbers),
    ("pdf/convert-to-word", t_pdf_to_word),
    ("pdf/convert-images-to-pdf", t_images_to_pdf),
    ("pdf/convert-pdf-to-images", t_pdf_to_images),
    ("pdf/compress", t_pdf_compress),
    ("pdf/protect-password", t_pdf_protect),
    ("pdf/remove-password", t_pdf_unprotect),
    ("pdf/validate", t_pdf_validate),
    ("word/merge", t_word_merge),
    ("word/convert (txt)", t_word_convert),
    ("word/compare", t_word_compare),
    ("word/extract-images", t_word_extract_images),
    ("word/watermark", t_word_watermark),
    ("word/watermark/preview", t_word_watermark_preview),
    ("word/filepath", t_word_filepath),
    ("excel/convert-batch", t_excel_convert_batch),
    ("excel/merge-all (sheets)", t_excel_merge_all),
    ("excel/extract-cells", t_excel_extract_cells),
    ("excel/split-by-column", t_excel_split_by_column),
    ("excel/split-sheets", t_excel_split_sheets),
]

for name, fn in CASES:
    case(name, fn)

print("\n" + "=" * 60)
passed = sum(1 for _, ok, _ in results if ok)
pulados = [(n, d) for n, ok, d in results if ok is None]
extra = (f" ({len(pulados)} pulada(s): recurso indisponivel aqui)"
         if pulados else "")
print(f"RESULTADO: {passed}/{len(results)} funcionalidades OK{extra}")
fails = [(n, d) for n, ok, d in results if ok is False]
if fails:
    print("\nFALHAS:")
    for n, d in fails:
        print(f"  - {n}: {d}")
if pulados:
    print("\nPULADAS (recurso indisponivel neste ambiente):")
    for n, d in pulados:
        print(f"  - {n}: {d}")
print(f"\nworkspace: {WS}")
sys.exit(1 if fails else 0)
