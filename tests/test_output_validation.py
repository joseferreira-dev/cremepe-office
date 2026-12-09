"""Validação de saída PDF pós-operação (output_validation + hook).

Toda operação que produz um PDF passa por _finish_job, que anexa
`validation` à resposta — o usuário fica sabendo na hora se a saída
está íntegra (pegaria corrupção tipo PyPDF2 no momento do merge).
"""
import pikepdf
import pytest

from helpers import post_sync
from utils.output_validation import validar_saida_pdf, _coletar_pdfs


# ===== unidade: _coletar_pdfs =====

def test_coleta_output_path_pdf():
    assert _coletar_pdfs({'output_path': 'a.pdf'}) == ['a.pdf']


def test_ignora_output_path_nao_pdf():
    # convert-to-word devolve .docx; pdf-to-images devolve .png
    assert _coletar_pdfs({'output_path': 'a.docx'}) == []
    assert _coletar_pdfs({'output_path': 'img.png'}) == []


def test_coleta_output_files_lista():
    data = {'output_files': ['p1.pdf', 'p2.pdf', 'nota.txt']}
    assert _coletar_pdfs(data) == ['p1.pdf', 'p2.pdf']


def test_coleta_combined_e_removed():
    data = {'combined_file': 'c.pdf', 'removed_output_path': 'r.pdf'}
    assert _coletar_pdfs(data) == ['c.pdf', 'r.pdf']


def test_sem_campos_pdf_devolve_vazio():
    assert _coletar_pdfs({'success': True, 'files': ['a.txt']}) == []
    assert _coletar_pdfs({}) == []


def test_nao_duplica_caminho_repetido():
    data = {'output_path': 'a.pdf', 'output_files': ['a.pdf', 'b.pdf']}
    assert _coletar_pdfs(data) == ['a.pdf', 'b.pdf']


# ===== unidade: validar_saida_pdf =====

def _pdf_ok(caminho):
    with pikepdf.new() as pdf:
        pdf.add_blank_page()
        pdf.save(str(caminho))


def _pdf_corrompido(caminho):
    """ /Contents apontando para dict (o defeito real do PyPDF2)."""
    with pikepdf.new() as pdf:
        page = pdf.add_blank_page()
        d = pikepdf.Dictionary()
        d[pikepdf.Name('/Type')] = pikepdf.Name('/FontDescriptor')
        page.obj[pikepdf.Name('/Contents')] = d
        pdf.save(str(caminho))


def test_saida_valida_recebe_validation_true(tmp_path):
    p = tmp_path / 'ok.pdf'
    _pdf_ok(p)
    data = validar_saida_pdf({'output_path': str(p)})
    assert data['validation']['valid'] is True
    assert data['validation']['checked'] == 1


def test_saida_corrompida_recebe_validation_false(tmp_path):
    p = tmp_path / 'ruim.pdf'
    _pdf_corrompido(p)
    data = validar_saida_pdf({'output_path': str(p)})
    assert data['validation']['valid'] is False
    assert data['validation']['issues']
    assert 'não stream' in data['validation']['issues'][0]


def test_nao_sobrescreve_validation_existente(tmp_path):
    """repair/validate já devolvem `validation` — não pode sobrescrever."""
    p = tmp_path / 'ok.pdf'
    _pdf_ok(p)
    data = {
        'output_path': str(p),
        'validation': {'valid': False, 'issues': ['do repair']},
    }
    out = validar_saida_pdf(data)
    assert out['validation']['issues'] == ['do repair']


def test_arquivo_inexistente_nao_adiciona_validation(tmp_path):
    data = validar_saida_pdf({'output_path': str(tmp_path / 'nao.pdf')})
    assert 'validation' not in data


def test_resposta_nao_pdf_nao_adiciona_validation():
    data = validar_saida_pdf({'output_path': 'saida.docx', 'success': True})
    assert 'validation' not in data


def test_lista_grande_valida_só_amostra(tmp_path):
    """ >3 arquivos: valida primeiro, meio e último (teto de performance)."""
    arquivos = []
    for i in range(7):
        p = tmp_path / f'parte{i}.pdf'
        if i in (0, 3, 6):       # amostra: primeiro, meio, último
            _pdf_corrompido(p)
        else:
            _pdf_ok(p)
        arquivos.append(str(p))

    data = validar_saida_pdf({'output_files': arquivos})
    # amostra = [0,3,6] -> todos corrompidos -> invalid
    assert data['validation']['valid'] is False
    assert data['validation']['checked'] == 3


def test_validacao_nunca_lanca(tmp_path):
    """validate_pdf com lixo não pode derrubar a operação."""
    p = tmp_path / 'lixo.pdf'
    p.write_bytes(b'nao e pdf')
    data = validar_saida_pdf({'output_path': str(p)})
    # ou valida (e reporta) ou não anota — mas NUNCA lança
    assert isinstance(data, dict)


# ===== integração: hook no _finish_job via API =====

def test_merge_anexa_validation_na_resposta(client, tmp_path, pdf_factory):
    a = pdf_factory(2, 'a.pdf')
    b = pdf_factory(2, 'b.pdf')
    out = tmp_path / 'merged.pdf'

    r = post_sync(client, '/api/pdf/merge', json={
        'pdf_paths': [str(a), str(b)],
        'output_path': str(out),
    })
    body = r.get_json()
    assert body['success'] is True
    assert body['validation']['valid'] is True


def test_compress_anexa_validation(client, tmp_path, pdf_factory):
    src = pdf_factory(3, 'doc.pdf')
    out = tmp_path / 'compactado.pdf'

    r = post_sync(client, '/api/pdf/compress', json={
        'input_path': str(src),
        'output_path': str(out),
        'compression_level': 'low',
    })
    body = r.get_json()
    assert body['success'] is True
    assert body['validation']['valid'] is True


def test_split_anexa_validation_com_output_files(client, tmp_path, pdf_factory):
    src = pdf_factory(4, 'doc.pdf')
    outdir = tmp_path / 'partes'
    outdir.mkdir()

    r = post_sync(client, '/api/pdf/split-fixed', json={
        'pdf_path': str(src),
        'output_dir': str(outdir),
        'pages_per_file': 2,
    })
    body = r.get_json()
    assert body['success'] is True
    assert body['validation']['valid'] is True
    assert body['validation']['checked'] >= 1


def test_operacao_sem_pdf_nao_tem_validation(client, tmp_path):
    """files/list não produz PDF -> sem campo validation."""
    r = post_sync(client, '/api/files/list', json={'dir': str(tmp_path)})
    body = r.get_json()
    assert body['success'] is True
    assert 'validation' not in body


def test_operacao_com_erro_nao_tenta_validar(client, tmp_path):
    """Job que falhou não passa pelo caminho de validação."""
    r = client.post('/api/pdf/merge', json={
        'pdf_paths': [str(tmp_path / 'nao.pdf')],
        'output_path': str(tmp_path / 'out.pdf'),
    })
    from helpers import wait_job
    job = wait_job(client, r.get_json()['job_id'])
    assert job['status'] == 'error'
    assert 'validation' not in (job.get('result') or {})
