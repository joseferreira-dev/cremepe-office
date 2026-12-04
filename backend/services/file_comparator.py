import os
import hashlib
import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Tuple, Optional
from utils.jobs import report_progress

def get_file_hash(filepath: Path, chunk_size=8192) -> str:
    """Calcula o hash MD5 de um arquivo."""
    hasher = hashlib.md5()
    with open(filepath, 'rb') as f:
        for chunk in iter(lambda: f.read(chunk_size), b''):
            hasher.update(chunk)
    return hasher.hexdigest()

def scan_directory(
    dir_path: str,
    recursive: bool = True,
    include_hidden: bool = False
) -> Dict[str, dict]:
    """
    Escaneia um diretório e retorna um dicionário com informações de cada arquivo.
    Chave: caminho relativo (usando / como separador).
    Valor: dict com 'path', 'size', 'mtime', 'hash' (calculado se necessário).
    """
    base_path = Path(dir_path)
    if not base_path.exists():
        raise FileNotFoundError(f"Diretório não encontrado: {dir_path}")

    files = {}
    if recursive:
        all_files = list(base_path.rglob("*"))
    else:
        all_files = list(base_path.glob("*"))

    for f in all_files:
        if not f.is_file():
            continue
        if not include_hidden and f.name.startswith('.'):
            continue
        rel_path = str(f.relative_to(base_path)).replace('\\', '/')
        stat = f.stat()
        files[rel_path] = {
            'path': str(f),
            'size': stat.st_size,
            'mtime': stat.st_mtime,
            'hash': None  # será preenchido sob demanda
        }
    return files

def compare_folders(
    source_dir: str,
    target_dir: str,
    recursive: bool = True,
    include_hidden: bool = False,
    compare_by_hash: bool = False
) -> Dict[str, any]:
    """
    Compara duas pastas e retorna diferenças.
    Retorna:
        {
            'only_in_source': [caminhos],
            'only_in_target': [caminhos],
            'modified_in_source': [caminhos],
            'identical': [caminhos],
            'source_files': dict,  # todos os arquivos da origem (para uso futuro)
            'target_files': dict,  # todos os arquivos do destino
            'total_source': int,
            'total_target': int
        }
    """
    source_files = scan_directory(source_dir, recursive, include_hidden)
    target_files = scan_directory(target_dir, recursive, include_hidden)

    # Preencher hashes se necessário
    if compare_by_hash:
        total_hash = len(source_files) + len(target_files)
        done_hash = 0
        for rel_path, info in source_files.items():
            info['hash'] = get_file_hash(Path(info['path']))
            done_hash += 1
            report_progress(done_hash, max(total_hash, 1))
        for rel_path, info in target_files.items():
            info['hash'] = get_file_hash(Path(info['path']))
            done_hash += 1
            report_progress(done_hash, max(total_hash, 1))

    only_in_source = []
    only_in_target = []
    modified_in_source = []
    identical = []

    all_paths = set(source_files.keys()) | set(target_files.keys())

    for rel_path in all_paths:
        in_src = rel_path in source_files
        in_tgt = rel_path in target_files

        if in_src and not in_tgt:
            only_in_source.append(rel_path)
        elif not in_src and in_tgt:
            only_in_target.append(rel_path)
        else:
            # em ambos – comparar
            src_info = source_files[rel_path]
            tgt_info = target_files[rel_path]
            if compare_by_hash:
                if src_info['hash'] == tgt_info['hash']:
                    identical.append(rel_path)
                else:
                    modified_in_source.append(rel_path)
            else:
                # comparar por data/hora e tamanho
                if src_info['size'] == tgt_info['size'] and src_info['mtime'] == tgt_info['mtime']:
                    identical.append(rel_path)
                else:
                    modified_in_source.append(rel_path)

    return {
        'only_in_source': only_in_source,
        'only_in_target': only_in_target,
        'modified_in_source': modified_in_source,
        'identical': identical,
        'source_files': source_files,
        'target_files': target_files,
        'total_source': len(source_files),
        'total_target': len(target_files)
    }

def sync_folders(
    source_dir: str,
    target_dir: str,
    recursive: bool = True,
    include_hidden: bool = False,
    compare_by_hash: bool = False,
    action: str = 'copy_to_target'  # 'copy_to_target', 'mirror'
) -> Dict[str, any]:
    """
    Sincroniza a pasta destino com a origem.
    action: 'copy_to_target' copia apenas novos/atualizados para destino.
            'mirror' remove arquivos que estão apenas no destino.
    Retorna resumo das operações.
    """
    # O destino pode ainda não existir (sync para pasta nova): cria ANTES
    # de comparar, senão scan_directory derruba a operação.
    target_path = Path(target_dir)
    target_path.mkdir(parents=True, exist_ok=True)

    comparison = compare_folders(source_dir, target_dir, recursive, include_hidden, compare_by_hash)

    source_path = Path(source_dir)
    copied = 0
    removed = 0
    skipped = 0

    to_copy = comparison['only_in_source'] + comparison['modified_in_source']
    to_remove = comparison['only_in_target'] if action == 'mirror' else []
    sync_total = len(to_copy) + len(to_remove)
    sync_done = 0

    # Rastro para o desfazer (diário): arquivos CRIADOS no destino
    # (desfazer apaga) e os SUBSTITUIDOS/REMOVIDOS (guardados em backup
    # ANTES — regra: nunca destruir sem conseguir guardar).
    from utils.journal import novo_id
    op_id = novo_id()
    criados: List[str] = []
    backup: List[Dict] = []

    # Copiar arquivos novos ou modificados para destino
    for rel_path in to_copy:
        sync_done += 1
        report_progress(sync_done, sync_total)
        src_file = Path(comparison['source_files'][rel_path]['path'])
        dest_file = target_path / rel_path
        dest_file.parent.mkdir(parents=True, exist_ok=True)
        try:
            if dest_file.exists():
                from utils.journal import guardar_backup
                copia = guardar_backup(dest_file, op_id)
                if copia is None:
                    # sem backup não há como desfazer -> não destrói
                    skipped += 1
                    continue
                backup.append({"origem": copia, "destino": str(dest_file)})
            else:
                criados.append(str(dest_file))
            shutil.copy2(str(src_file), str(dest_file))
            copied += 1
        except Exception:
            skipped += 1

    # Se mirror, remover arquivos que estão apenas no destino
    if action == 'mirror':
        for rel_path in to_remove:
            sync_done += 1
            report_progress(sync_done, sync_total)
            dest_file = target_path / rel_path
            try:
                if dest_file.exists():
                    from utils.journal import guardar_backup
                    copia = guardar_backup(dest_file, op_id)
                    if copia is None:
                        skipped += 1
                        continue
                    backup.append({"origem": copia, "destino": str(dest_file)})
                    dest_file.unlink()
                    removed += 1
            except Exception:
                pass
        # Remover pastas vazias no destino (após exclusão)
        for root, dirs, files in os.walk(target_path, topdown=False):
            # Não remove a raiz
            if root == str(target_path):
                continue
            try:
                if not os.listdir(root):
                    os.rmdir(root)
            except OSError:
                pass

    if criados or backup:
        from utils.journal import registrar
        registrar("sync", [], criados=criados, backup=backup, op_id=op_id)

    return {
        'copied': copied,
        'removed': removed,
        'skipped': skipped,
        'total_source': comparison['total_source'],
        'total_target': comparison['total_target']
    }