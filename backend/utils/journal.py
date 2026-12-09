"""Diário de operações destrutivas — permite desfazer a última ação.

Por que existe: "Renomear em Lote", "Organizar por Extensão" e
"Sincronizar Pastas" alteram arquivos REAIS do usuário. Sem rastro, um
clique errado é definitivo.

Modelo:
  - rename/move  -> entradas [{"de": original, "para": novo}]; desfazer
                    renomeia de volta (zero custo de disco)
  - sync         -> tambem guarda o que foi CRIADO no destino (desfazer
                    apaga) e o que foi SUBSTITUIDO/REMOVIDO, que e
                    copiado para a pasta de backup antes (desfazer
                    restaura)

O diário NUNCA pode derrubar a operação principal: falhas de I/O viram
warning no log e são engolidas.

Diretório: mesma base do logger (LOCALAPPDATA/CREMEPE Office no
Windows), com override CREMEPE_JOURNAL_DIR para os testes isolarem.
"""
import json
import logging
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
log = logging.getLogger(__name__)

ARQUIVO = "journal.json"
MAX_OPS = 50            # operações guardadas (mais antigas descartam)
MAX_ENTRADAS = 5000     # limite por operação (segurança)


def _dir() -> Path:
    """Diretório do diário (mesma convenção do logger)."""
    override = os.environ.get("CREMEPE_JOURNAL_DIR")
    if override:
        raiz = Path(override)
    elif sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        raiz = Path(base) / "CREMEPE Office"
    else:
        base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
        raiz = Path(base) / "cremepe-office"
    try:
        raiz.mkdir(parents=True, exist_ok=True)
    except OSError:
        raiz = Path(tempfile.gettempdir()) / "cremepe-office-journal"
        raiz.mkdir(parents=True, exist_ok=True)
    return raiz


def _caminho() -> Path:
    return _dir() / ARQUIVO


def _preservar_corrompido(p: Path) -> None:
    """Move um diário ilegível para o lado, sem apagar a evidência."""
    try:
        destino = p.with_name(
            f"{p.stem}.corrupt-"
            f"{datetime.now().strftime('%Y%m%d-%H%M%S')}{p.suffix}")
        os.replace(p, destino)
        log.error("journal: copia ruim movida para %s", destino)
    except OSError as exc:
        log.error("journal: nao consegui preservar o diario (%s)", exc)


def _ler() -> list:
    p = _caminho()
    if not p.exists():
        return []
    try:
        dados = json.loads(p.read_text(encoding="utf-8"))
        return dados if isinstance(dados, list) else []
    except (OSError, ValueError) as e:
        # NÃO silenciar: diário ilegível = perder o desfazer de todas as
        # pendências. Preserva o arquivo (o próximo _gravar() iria
        # sobrescrevê-lo) e segue com a lista vazia.
        log.error("journal: ilegivel (%s) — preservando", e)
        _preservar_corrompido(p)
        return []


def _gravar(ops: list) -> None:
    """Grava ATOMICAMENTE: escreve em `.tmp` e troca com `os.replace()`.

    Um `write_text()` direto interrompido no meio (crash, queda de
    energia) deixa o JSON pela metade — e `_ler()` trataria aquilo como
    "diário vazio", perdendo TODO o histórico de desfazer em silêncio.
    `os.replace()` é atômico no Windows (MoveFileEx) e no POSIX.
    """
    alvo = _caminho()
    tmp = alvo.with_name(alvo.name + ".tmp")
    try:
        tmp.write_text(
            json.dumps(ops[-MAX_OPS:], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(tmp, alvo)
    except OSError as e:
        # o arquivo original continua intacto (o replace não rodou)
        log.warning("journal: nao gravou (%s)", e)
        return
    _podar_backups({o.get("id") for o in ops[-MAX_OPS:]})


def _podar_backups(vivos: set) -> None:
    """Apaga pastas de backup de operações já descartadas do diário.

    Sem isto os backups do sync cresceriam SEM LIMITE no disco: o diário
    guarda MAX_OPS operações, então só as pastas dessas sobrevivem.
    """
    raiz = _dir() / "backup"
    try:
        filhos = list(raiz.iterdir())
    except OSError:
        return
    for p in filhos:
        if p.name not in vivos:
            shutil.rmtree(p, ignore_errors=True)


def registrar(operacao: str, entradas: List[Dict], criados: Optional[List[str]] = None,
              backup: Optional[List[Dict]] = None, op_id: Optional[str] = None) -> str:
    """Registra uma operação destrutiva e devolve o id dela.

    entradas: [{"de": original, "para": novo}] — rename/move (desfazer
              renomeia de volta)
    criados : caminhos criados no destino pelo sync (desfazer apaga)
    backup  : [{"origem": caminho_no_backup, "destino": original}] —
              arquivos substituídos/removidos, copiados antes (desfazer
              restaura)
    op_id   : id pré-existente (o sync gera o id ANTES, para a pasta de
              backup, e reutiliza aqui — senão diário e backup não batem)
    """
    ops = _ler()
    op_id = op_id or novo_id()
    ops.append({
        "id": op_id,
        "operacao": operacao,
        "quando": datetime.now().isoformat(timespec="seconds"),
        "desfeito": False,
        "entradas": (entradas or [])[:MAX_ENTRADAS],
        "criados": (criados or [])[:MAX_ENTRADAS],
        "backup": (backup or [])[:MAX_ENTRADAS],
    })
    _gravar(ops)
    return op_id


def novo_id() -> str:
    """Id de operação ÚNICO e seguro para nome de pasta no Windows.

    '%Y%m%d-%H%M%S' não tem ':' (ilegal em nome de arquivo no Windows),
    MAS tem granularidade de1 SEGUNDO: duas operações no mesmo segundo
    recebiam o mesmo id, e `atualizar()` (que casa por id) marcava TODAS
    como desfeitas — sem ter desfeito nada em disco para as irmãs.
    Os microssegundos resolvem a colisão (inclusive entre processos).
    """
    agora = datetime.now()
    return f"{agora.strftime('%Y%m%d-%H%M%S')}-{agora.microsecond:06d}"


def _seguro(op_id: str) -> str:
    """Sanitiza um op_id vindo de fora (nunca quebrar por caractere ilegal)."""
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", op_id) or "op"


def guardar_backup(destino: Path, op_id: str) -> Optional[str]:
    """Copia `destino` para a pasta de backup da operação.

    Chamado ANTES de sobrescrever/apagar no sync — é o que torna o
    desfazer possível. Devolve o caminho no backup, ou None em falha
    (quem chama deve ENTÃO pular a destruição: nunca destruir sem
    conseguir guardar).

    Estrutura plana com índice (0001_nome.ext) para evitar colisão de
    nomes vindos de pastas diferentes; o caminho original fica registrado
    no diário.
    """
    try:
        pasta = _dir() / "backup" / _seguro(op_id)
        pasta.mkdir(parents=True, exist_ok=True)
        n = len(list(pasta.iterdir())) + 1
        alvo = pasta / f"{n:04d}_{destino.name}"
        tentativa = 1
        while alvo.exists():
            alvo = pasta / f"{n:04d}_{tentativa}_{destino.name}"
            tentativa += 1
        shutil.copy2(str(destino), str(alvo))
        return str(alvo)
    except OSError as e:
        log.warning("journal: backup falhou para %s (%s)", destino, e)
        return None


def limpar_backups(op_id: str) -> None:
    """Remove a pasta de backup de uma operação já desfeita."""
    shutil.rmtree(_dir() / "backup" / _seguro(op_id), ignore_errors=True)


def ultima_pendente() -> Optional[Dict]:
    """Última operação ainda não desfeita (com algo a desfazer)."""
    for op in reversed(_ler()):
        if op.get("desfeito"):
            continue
        if op.get("entradas") or op.get("criados") or op.get("backup"):
            return op
    return None


def atualizar(op_id: str, entradas=None, criados=None, backup=None) -> None:
    """Guarda o estado parcial após um desfazer pela metade.

    Casa apenas com a ÚLTIMA ocorrência do id: diários gravados por
    versões antigas podem ter ids repetidos (granularidade de1s) e
    atualizar todos eles apagaria as listas de operações que NÃO foram
    desfeitas — abandonando o desfazer delas em silêncio.
    """
    ops = _ler()
    alvo = next((o for o in reversed(ops) if o.get("id") == op_id), None)
    if alvo is None:
        return
    if entradas is not None:
        alvo["entradas"] = entradas
    if criados is not None:
        alvo["criados"] = criados
    if backup is not None:
        alvo["backup"] = backup
    if not alvo.get("entradas") and not alvo.get("criados") \
            and not alvo.get("backup"):
        alvo["desfeito"] = True
    _gravar(ops)


def _irrecuperavel(op: Dict) -> bool:
    """Nada mais pode ser restaurado desta operação: os alvos sumiram.

    Uma operação morta na frente da fila faria o usuário receber
    "não encontrado" em vez de desfazer a operação DELE (foi assim que
    um resíduo de teste bloqueou o desfazer real na validação).
    """
    for e in op.get("entradas") or []:
        if Path(e["para"]).exists():
            return False
    for c in op.get("criados") or []:
        if Path(c).exists():
            return False
    for b in op.get("backup") or []:
        if Path(b["origem"]).exists():
            return False
    return True


def previsao() -> Dict:
    """O que a próxima operação pendente iria desfazer, SEM executar nada.

    Alimenta a prévia da barra de desfazer: o usuário vê QUAIS arquivos
    mudam antes de clicar — desfazer às vezes dá medo justamente porque
    não se sabe o que ele vai tocar.

    Só leitura (nenhum efeito colateral): mortas são puladas aqui, igual
    ao `desfazer()`, senão a prévia mostraria uma operação que ele vai
    descartar.
    """
    for op in reversed(_ler()):
        if op.get("desfeito"):
            continue
        if not (op.get("entradas") or op.get("criados") or op.get("backup")):
            continue
        if _irrecuperavel(op):
            continue
        itens: List[Dict] = []
        for e in op.get("entradas") or []:
            itens.append({"tipo": "renomear",
                          "de": e.get("de", ""), "para": e.get("para", "")})
        for c in op.get("criados") or []:
            itens.append({"tipo": "remover", "caminho": c})
        for b in op.get("backup") or []:
            itens.append({"tipo": "restaurar",
                          "caminho": b.get("destino", "")})
        return {"operacao": op.get("operacao"), "total": len(itens),
                "itens": itens}
    return {"operacao": None, "total": 0, "itens": []}


def desfazer() -> Dict:
    """Desfaz a última operação pendente.

    Devolve {"ok", "restaurados", "total", "erros", "operacao"}.

    Operações cujos alvos sumiram (apagados à mão, resíduo de teste)
    são marcadas como resolvidas e a fila segue para a ANTERIOR — sem
    isso elas bloqueariam o desfazer real do usuário.
    """
    for _ in range(MAX_OPS):
        op = ultima_pendente()
        if not op:
            break
        if _irrecuperavel(op):
            log.info("journal: op %s (%s) sem alvos — descartada",
                     op.get("id"), op.get("operacao"))
            atualizar(op["id"], entradas=[], criados=[], backup=[])
            continue
        return _desfazer_op(op)
    return {"ok": False, "restaurados": 0, "total": 0,
            "erros": ["Nenhuma operação para desfazer."], "operacao": None}


def _desfazer_op(op: Dict) -> Dict:
    """Aplica o desfazer de UMA operação.

    Um desfazer PARCIAL atualiza o diário com o que restou, permitindo
    nova tentativa — nunca marca como desfeito se algo ficou pendente.
    """
    restaurados = 0
    erros: List[str] = []
    total = (len(op.get("entradas") or [])
             + len(op.get("criados") or [])
             + len(op.get("backup") or []))

    #1) renames/moves: volta para o caminho original
    restantes = []
    for e in op.get("entradas") or []:
        atual = Path(e["para"])
        original = Path(e["de"])
        if not atual.exists():
            restantes.append(e)
            erros.append(f"não encontrado: {atual}")
            continue
        if original.exists():
            restantes.append(e)
            erros.append(f"destino já ocupado: {original}")
            continue
        try:
            atual.rename(original)
            restaurados += 1
        except OSError as exc:
            restantes.append(e)
            erros.append(f"{atual.name}: {exc}")

    #2) arquivos criados pelo sync: apaga
    restantes_criados = []
    for caminho in op.get("criados") or []:
        p = Path(caminho)
        if not p.exists():
            continue  # já não existe — nada a desfazer
        try:
            p.unlink()
            restaurados += 1
        except OSError as exc:
            restantes_criados.append(caminho)
            erros.append(f"{p.name}: {exc}")

    #3) backup: restaura substituídos/removidos
    restantes_backup = []
    for b in op.get("backup") or []:
        origem = Path(b["origem"])
        destino = Path(b["destino"])
        if not origem.exists():
            restantes_backup.append(b)
            erros.append(f"backup ausente: {origem}")
            continue
        try:
            destino.parent.mkdir(parents=True, exist_ok=True)
            origem.replace(destino)
            restaurados += 1
        except OSError as exc:
            restantes_backup.append(b)
            erros.append(f"{origem.name}: {exc}")

    atualizar(op["id"], entradas=restantes, criados=restantes_criados,
              backup=restantes_backup)

    if not restantes and not restantes_criados and not restantes_backup:
        # Desfeito por completo: o backup cumpriu seu papel e some —
        # senão ocuparia disco para sempre.
        limpar_backups(op["id"])

    return {
        "ok": not erros,
        "restaurados": restaurados,
        "total": total,
        "erros": erros,
        "operacao": op.get("operacao"),
    }
