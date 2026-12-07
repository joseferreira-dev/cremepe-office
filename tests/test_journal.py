"""Diário de operações destrutivas (undo) — rename / organize / sync.

Cobre o backend/utils/journal.py e o wiring nos3 serviços destrutivos:
o undo precisa DESFAZER de verdade no disco, não só marcar um flag.
"""
import os
from pathlib import Path

import pytest

from utils.journal import desfazer, guardar_backup, registrar, ultima_pendente


@pytest.fixture()
def diario(tmp_path, monkeypatch):
    """Aponta o diário para uma pasta isolada (nunca o LOCALAPPDATA real)."""
    monkeypatch.setenv("CREMEPE_JOURNAL_DIR", str(tmp_path / "journal"))
    return tmp_path / "journal"


def _pasta_diario() -> Path:
    return Path(os.environ["CREMEPE_JOURNAL_DIR"])


def _ler_diario() -> list:
    import json
    p = _pasta_diario() / "journal.json"
    return json.loads(p.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- unitario


def test_registrar_e_listar(diario):
    op = registrar("rename", [{"de": "/a", "para": "/b"}])
    assert op
    pend = ultima_pendente()
    assert pend is not None and pend["operacao"] == "rename"
    assert pend["entradas"][0] == {"de": "/a", "para": "/b"}


def test_nada_a_desfazer(diario):
    r = desfazer()
    assert r["ok"] is False
    assert r["restaurados"] == 0
    assert "desfazer" in r["erros"][0].lower()


def test_diario_corrompido_e_preservado(diario):
    """JSON truncado: não explode, preserva a cópia ruim e segue.

    O risco real era silencioso: `_ler()` devolvia [] e o próximo
    `_gravar()` SOBRESCREVERIA o arquivo, perdendo o desfazer de todas
    as pendências sem ninguém perceber.
    """
    d = _pasta_diario()
    d.mkdir(parents=True, exist_ok=True)
    (d / "journal.json").write_text('[{"id": "x", "operacao"',
                                    encoding="utf-8")

    assert ultima_pendente() is None          # leitura falha -> vazio
    assert desfazer()["ok"] is False          # e nada explode

    # a copia ruim foi MOVIDA para o lado (o proximo gravar ia apagar)
    ruins = list(d.glob("journal.corrupt-*.json"))
    assert ruins, "diario corrompido nao foi preservado"
    assert not (d / "journal.json").exists()

    # e dá para recomeçar do zero
    assert registrar("rename", [{"de": "/a", "para": "/b"}])
    assert _ler_diario()[0]["operacao"] == "rename"


def test_gravacao_atomica_nao_deixa_debris(diario):
    """Grava em .tmp e troca com os.replace() — nada de arquivo pela metade."""
    registrar("rename", [{"de": "/a", "para": "/b"}])
    d = _pasta_diario()
    assert (d / "journal.json").exists(), "diario nao gravado"
    assert not (d / "journal.json.tmp").exists(), ".tmp deixado para tras"
    assert _ler_diario()[0]["operacao"] == "rename"


def test_desfazer_pula_operacao_morta_e_acha_a_anterior(diario, tmp_path):
    """Operação sem alvos não pode bloquear o desfazer real do usuário.

    Resíduo de teste apontando para arquivo inexistente fazia o usuário
    receber "não encontrado" em vez de desfazer a operação dele.
    """
    from services.file_manager import rename_files_in_batch

    #1a operação: VIVA (os arquivos existem e serão renomeados)
    vivos = []
    for nome in ("a.txt", "b.txt"):
        p = tmp_path / nome
        p.write_text("x", encoding="utf-8")
        vivos.append(str(p))
    assert rename_files_in_batch(vivos, prefix="novo_",
                                 use_original_name=True) == 2
    assert (tmp_path / "novo_a.txt").exists()

    #2a operacao registrada DEPOIS (fica na frente), com alvos que nao existem
    registrar("organize", [{"de": str(tmp_path / "morto.txt"),
                            "para": str(tmp_path / "nao-existe.txt")}])

    r = desfazer()
    assert r["ok"] is True, r
    assert r["operacao"] == "rename", "desfez a morta em vez da viva"
    # a viva foi desfeita de verdade
    assert (tmp_path / "a.txt").exists()
    assert (tmp_path / "b.txt").exists()
    assert not (tmp_path / "novo_a.txt").exists()
    # e a morta saiu da fila (senao voltaria a bloquear)
    morta = [o for o in _ler_diario() if o["operacao"] == "organize"]
    assert morta and morta[0]["desfeito"] is True


def test_guardar_backup_copia(diario, tmp_path):
    alvo = tmp_path / "arquivo.txt"
    alvo.write_text("conteudo original", encoding="utf-8")
    caminho = guardar_backup(alvo, "2026-01-01T00:00:00")
    assert caminho and Path(caminho).exists()
    assert Path(caminho).read_text(encoding="utf-8") == "conteudo original"


def test_backup_podado_fora_do_diario(diario, tmp_path):
    """Retenção: backup de operação já DESCARTADA do diário é apagado.

    Sem poda os backups do sync creceriam sem limite no disco (o diário
    guarda só MAX_OPS operações). O da operação VIVA precisa sobreviver.
    """
    alvo = tmp_path / "x.txt"
    alvo.write_text("v", encoding="utf-8")
    raiz = _pasta_diario() / "backup"

    # backup de uma operacao que NAO esta no diário (descartada)
    guardar_backup(alvo, "19990101-000000")
    assert (raiz / "19990101-000000").exists()

    # registrar roda a poda: o orfao some
    op = registrar("sync", [], backup=[{"origem": "a", "destino": "b"}])
    assert not (raiz / "19990101-000000").exists(), "backup orfao nao podado"

    # backup da operacao VIVA (presente no diário) sobrevive a proxima poda
    guardar_backup(alvo, op)
    registrar("sync", [], backup=[])
    assert (raiz / op).exists(), "backup vivo foi apagado"


# ------------------------------------------------------------ integracao


def test_rename_e_desfazer(diario, tmp_path):
    from services.file_manager import rename_files_in_batch

    originais = []
    for nome in ("a.txt", "b.txt"):
        p = tmp_path / nome
        p.write_text("x", encoding="utf-8")
        originais.append(str(p))

    assert rename_files_in_batch(originais, prefix="doc_",
                                 use_original_name=True) == 2
    assert (tmp_path / "doc_a.txt").exists()
    assert not (tmp_path / "a.txt").exists()

    r = desfazer()
    assert r["ok"] is True and r["restaurados"] == 2
    assert (tmp_path / "a.txt").exists()
    assert (tmp_path / "b.txt").exists()
    assert not (tmp_path / "doc_a.txt").exists()
    # desfeito -> nao aparece de novo
    assert ultima_pendente() is None


def test_organize_e_desfazer(diario, tmp_path):
    from controllers.file_controller import FileController

    (tmp_path / "foto.jpg").write_text("img", encoding="utf-8")
    (tmp_path / "nota.txt").write_text("txt", encoding="utf-8")

    ctrl = FileController()
    assert ctrl.organize_by_extension(str(tmp_path), recursive=False,
                                      copy=False) == 2
    assert (tmp_path / "JPG" / "foto.jpg").exists()
    assert (tmp_path / "TXT" / "nota.txt").exists()

    r = desfazer()
    assert r["ok"] is True and r["restaurados"] == 2
    assert (tmp_path / "foto.jpg").exists()
    assert (tmp_path / "nota.txt").exists()
    assert not (tmp_path / "JPG" / "foto.jpg").exists()


def test_sync_copia_e_desfazer_apaga(diario, tmp_path):
    from services.file_comparator import sync_folders

    src = tmp_path / "origem"
    src.mkdir()
    (src / "novo.txt").write_text("conteudo", encoding="utf-8")
    dst = tmp_path / "destino"

    res = sync_folders(str(src), str(dst), recursive=True,
                       action="copy_to_target")
    assert res["copied"] == 1
    assert (dst / "novo.txt").exists()

    r = desfazer()
    assert r["ok"] is True and r["restaurados"] == 1
    # o que o sync CRIU some; a origem fica intacta
    assert not (dst / "novo.txt").exists()
    assert (src / "novo.txt").exists()


def test_sync_sobrescreve_e_desfazer_restaura(diario, tmp_path):
    from services.file_comparator import sync_folders

    src = tmp_path / "origem"
    src.mkdir()
    dst = tmp_path / "destino"
    dst.mkdir()
    (src / "doc.txt").write_text("NOVO conteudo bem maior", encoding="utf-8")
    (dst / "doc.txt").write_text("ANTIGO", encoding="utf-8")

    res = sync_folders(str(src), str(dst), action="copy_to_target")
    assert res["copied"] == 1
    assert (dst / "doc.txt").read_text(encoding="utf-8").startswith("NOVO")

    r = desfazer()
    assert r["ok"] is True and r["restaurados"] == 1
    # backup restaurou a versao anterior
    assert (dst / "doc.txt").read_text(encoding="utf-8") == "ANTIGO"


def test_desfazer_completo_limpa_o_backup(diario, tmp_path):
    """Backup cumprindo papel some: senão ocuparia disco para sempre."""
    from services.file_comparator import sync_folders

    src = tmp_path / "origem"
    src.mkdir()
    dst = tmp_path / "destino"
    dst.mkdir()
    (src / "doc.txt").write_text("NOVO", encoding="utf-8")
    (dst / "doc.txt").write_text("ANTIGO", encoding="utf-8")

    sync_folders(str(src), str(dst), action="copy_to_target")
    pasta_backup = _pasta_diario() / "backup"
    assert any(pasta_backup.iterdir()), "sync nao guardou backup"

    r = desfazer()
    assert r["ok"] is True
    assert (dst / "doc.txt").read_text(encoding="utf-8") == "ANTIGO"
    assert not any(pasta_backup.iterdir()), "backup nao limpo apos desfazer"


# ============================ ids ============================

def test_novo_id_e_unico_no_mesmo_segundo(diario):
    """Nenhuma colisão, mesmo disparando tudo no mesmo segundo.

    Ids repetidos (granularidade de1s) faziam `atualizar()` marcar TODAS
    as operações daquele segundo como desfeitas — sem ter desfeito nada
    em disco para as irmãs. Bug encontrado na validação do backend.exe.
    """
    from utils.journal import novo_id
    ids = {novo_id() for _ in range(500)}
    assert len(ids) == 500, f"colisao de id: {len(ids)} unicos de500"


def test_atualizar_legado_com_id_repetido_nao_apaga_irmaos(diario):
    """Diário gravado por versão antiga (ids repetidos): só o ALVO muda."""
    import json
    from utils.journal import atualizar

    ops_legados = [
        {"id": "20260101-120000", "operacao": "rename",
         "quando": "2026-01-01T12:00:00", "desfeito": False,
         "entradas": [{"de": "/a", "para": "/b"}],
         "criados": [], "backup": []},
        {"id": "20260101-120000", "operacao": "organize",   # MESMO id
         "quando": "2026-01-01T12:00:00", "desfeito": False,
         "entradas": [{"de": "/c", "para": "/d"}],
         "criados": [], "backup": []},
    ]
    alvo = _pasta_diario()
    alvo.mkdir(parents=True, exist_ok=True)
    (alvo / "journal.json").write_text(
        json.dumps(ops_legados), encoding="utf-8")

    atualizar("20260101-120000", entradas=[], criados=[], backup=[])

    depois = _ler_diario()
    assert depois[0]["desfeito"] is False, "irmao foi marcado sem desfazer"
    assert depois[0]["entradas"] == [{"de": "/a", "para": "/b"}]
    assert depois[1]["desfeito"] is True
    assert depois[1]["entradas"] == []
