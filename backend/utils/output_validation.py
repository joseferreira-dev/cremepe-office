"""Validação de saída PDF pós-operação.

Após CADA operação que produz um PDF, roda validate_pdf na saída e
anexa `validation` à resposta — o usuário fica sabendo na hora se o
arquivo gerado está íntegro, sem precisar lembrar de validar depois.

Por que aqui (e não em cada rota):
  - _finish_job é o ÚNICO ponto por onde toda operação assíncrona
    passa; adicionar em cada rota seria15 duplicações
  - convencção sobre configuração: se a resposta tem output_path
    terminando em .pdf, valida — nenhuma rota precisa mudar

Regras:
  - NUNCA falha a operação: o arquivo foi gerado, só pode estar
    corrompido; validação é anotativa
  - não sobrescreve `validation` já existente (repair/validate já
    devolvem o próprio)
  - pula saídas que não são PDF (.docx, .png, etc.)
  - teto de arquivos: multi-file (split/extract) valida até3 — todos
    saem do mesmo código, se um está corrompido provavelmente todos
    estão; validar100 arquivos custaria minutos
"""
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# teto de arquivos validados por operação (multi-file)
_MAX_ARQUIVOS = 3

# campos da resposta que podem conter saídas PDF
_CAMPOS_ARQUIVO = ('output_path', 'combined_file', 'removed_output_path')
_CAMPOS_LISTA = ('output_files',)


def _coletar_pdfs(data: dict) -> list[str]:
    """Caminhos de PDF na resposta (arquivo único + lista), sem duplicar."""
    achados: list[str] = []

    for campo in _CAMPOS_ARQUIVO:
        valor = data.get(campo)
        if isinstance(valor, str) and valor.lower().endswith('.pdf'):
            achados.append(valor)

    for campo in _CAMPOS_LISTA:
        valor = data.get(campo)
        if isinstance(valor, list):
            for item in valor:
                if isinstance(item, str) and item.lower().endswith('.pdf'):
                    achados.append(item)

    # remove duplicatas preservando ordem
    vistos = set()
    unicos = []
    for c in achados:
        if c not in vistos:
            vistos.add(c)
            unicos.append(c)
    return unicos


def _validar_um(caminho: str) -> dict | None:
    """validate_pdf num arquivo; None se o arquivo não existe."""
    if not Path(caminho).is_file():
        return None
    try:
        from services.pdf_processor import validate_pdf
        resultado = validate_pdf(caminho)
        if resultado.get('valid'):
            return {'valid': True, 'file': Path(caminho).name}
        # só os problemas (o detalhe completo é grande)
        issues = [
            f"{c['id']}: {c['detail']}"
            for c in resultado.get('checks', [])
            if c['status'] == 'error'
        ]
        return {
            'valid': False,
            'file': Path(caminho).name,
            'issues': issues[:10],
        }
    except Exception as exc:
        # validação nunca pode derrubar a operação que já concluiu
        logger.warning('Validação de saída falhou (%s): %s', caminho, exc)
        return None


def validar_saida_pdf(data: dict) -> dict:
    """Anexa `validation` à resposta se ela produziu PDF(s).

    Idempotente: se `validation` já existe (repair/validate), devolve
    sem mexer. Retorna o MESMO dict (mutado) para encadear.
    """
    if not isinstance(data, dict) or 'validation' in data:
        return data

    pdfs = _coletar_pdfs(data)
    if not pdfs:
        return data

    # teto: primeiro, meio e último (ou os3 primeiros se poucos)
    if len(pdfs) > _MAX_ARQUIVOS:
        meio = pdfs[len(pdfs) // 2]
        amostra = list(dict.fromkeys([pdfs[0], meio, pdfs[-1]]))
    else:
        amostra = pdfs

    resultados = []
    for caminho in amostra:
        r = _validar_um(caminho)
        if r is not None:
            resultados.append(r)

    if not resultados:
        return data

    todos_ok = all(r['valid'] for r in resultados)
    validation: dict = {'valid': todos_ok, 'checked': len(resultados)}
    if not todos_ok:
        validation['issues'] = [
            f"{r['file']}: {issue}"
            for r in resultados
            if not r['valid']
            for issue in r.get('issues', ['problema não detalhado'])
        ][:10]

    data['validation'] = validation
    return data
