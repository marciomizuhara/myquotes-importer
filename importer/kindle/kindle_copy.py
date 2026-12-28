import shutil
import time
import sqlite3
import subprocess
import tempfile
from pathlib import Path
import win32com.client

from importer.config import INPUT_DIR, INPUT_FILE, BACKUP_DIR

EXTRACTOR_DIR = Path(r'N:\Projects\kindle-highlights')
EXTRACTOR_PYTHON = EXTRACTOR_DIR / '.venv' / 'Scripts' / 'python.exe'
COPY_TIMEOUT = 300


def _folder(root, *parts):
    for part in parts:
        item = root.ParseName(part)
        if item is None or not item.IsFolder:
            raise FileNotFoundError(part)
        root = item.GetFolder
    return root


def find_kindle_file():
    print('🔍 Procurando o Kindle conectado...')
    for c in range(65, 91):
        path = Path(f'{chr(c)}:\\documents\\My Clippings.txt')
        if path.is_file():
            return path
    shell = win32com.client.Dispatch('Shell.Application')
    for item in shell.NameSpace(17).Items():
        if 'kindle' in item.Name.lower():
            print(f'📘 Kindle detectado via MTP: {item.Name}')
            root = _folder(item.GetFolder, 'Internal Storage')
            docs = _folder(root, 'documents')
            clipping = docs.ParseName('My Clippings.txt')
            return clipping if clipping is not None else ('modern', root)
    return None


def _filename(item):
    # MTP display names can omit extensions; use the canonical name.
    name = item.ExtendedProperty('System.FileName')
    if not name:
        name = item.Name
        if not item.IsFolder and '.' not in name:
            raise RuntimeError(f'Nome completo indisponível via MTP: {name}')
    return str(name)


def _copy_tree(shell, item, destination):
    destination.mkdir(parents=True, exist_ok=True)
    name = _filename(item)
    path = destination / name
    if item.IsFolder:
        path.mkdir(exist_ok=True)
        for child in item.GetFolder.Items():
            _copy_tree(shell, child, path)
        return path
    size = item.ExtendedProperty('System.Size')
    if size is None or size == '':
        size = item.Size
    size = int(size)
    target = shell.NameSpace(str(destination.resolve()))
    if target is None:
        raise RuntimeError(f'Destino MTP inválido: {destination}')
    print(f'📄 Copiando: {name}')
    target.CopyHere(item, 16)
    deadline = time.monotonic() + COPY_TIMEOUT
    while time.monotonic() < deadline:
        if path.is_file() and path.stat().st_size == size:
            try:
                with path.open('rb') as stream:
                    stream.read(1)
                return path
            except OSError:
                pass
        time.sleep(0.5)
    raise TimeoutError(f'Cópia MTP incompleta: {name} ({size} bytes esperados)')


def _extract_modern(root, workspace):
    shell = win32com.client.Dispatch('Shell.Application')
    source = workspace / 'kindle_source'
    annotations = _folder(root, 'system', 'ksdk', '.annotations')
    db_count = 0
    for account in annotations.Items():
        if not account.IsFolder or not (account.Name.startswith('amzn1.account.') or account.Name == 'anonymous'):
            continue
        dest = source / 'system' / 'ksdk' / '.annotations' / account.Name
        for item in account.GetFolder.Items():
            if item.Name.startswith('ksdk_annotation_v'):
                path = _copy_tree(shell, item, dest)
                if path.suffix.lower() == '.db':
                    db_count += 1
    if not db_count:
        raise FileNotFoundError('Nenhum SQLite de anotações encontrado')
    for path in source.rglob('ksdk_annotation_v*.db'):
        conn = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)
        try:
            if conn.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                raise RuntimeError(f'SQLite inválido: {path.name}')
        finally:
            conn.close()
    docs = _folder(root, 'documents')
    for item in docs.Items():
        if item.Name.lower() in ('.cache', 'dictionaries'):
            continue
        _copy_tree(shell, item, source / 'documents')
    if not EXTRACTOR_PYTHON.is_file():
        raise FileNotFoundError(EXTRACTOR_PYTHON)
    output = workspace / 'output'
    result = subprocess.run(
        [str(EXTRACTOR_PYTHON), str(EXTRACTOR_DIR / 'kindle_highlights.py'),
         str(source), str(output), '--lang', 'en'],
        cwd=str(EXTRACTOR_DIR), capture_output=True, text=True,
        encoding='utf-8', errors='replace',
        env=dict(__import__('os').environ, PYTHONIOENCODING='utf-8'),
        timeout=600,
    )
    print(result.stdout)
    if result.stderr:
        print(result.stderr)
    result.check_returncode()
    report = output / 'report.txt'
    if not report.is_file():
        raise RuntimeError('Relatório do extrator ausente')
    if any(line.lstrip().startswith(('MISSING', 'UNREADABLE')) for line in report.read_text(encoding='utf-8').splitlines()):
        raise RuntimeError('Extração incompleta; backup preservado')
    return output / 'My Clippings.txt'


def _publish(source, destination):
    with tempfile.NamedTemporaryFile(dir=str(destination.parent), delete=False) as handle:
        temp = Path(handle.name)
    try:
        shutil.copy2(source, temp)
        temp.replace(destination)
    finally:
        if temp.exists():
            temp.unlink()


def copy_from_kindle():
    print('📥 Iniciando obtenção do My Clippings.txt...')
    print(f'📌 INPUT_DIR = {INPUT_DIR}')
    print(f'📌 INPUT_FILE = {INPUT_FILE}')
    print(f'📌 BACKUP_DIR = {BACKUP_DIR}')
    try:
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        INPUT_DIR.mkdir(parents=True, exist_ok=True)
        backup_path = BACKUP_DIR / 'My Clippings.txt'
        item = find_kindle_file()
        if item is None:
            if not backup_path.is_file():
                print('❌ Nenhum Kindle conectado e nenhum backup encontrado.')
                return False
            _publish(backup_path, INPUT_FILE)
            print(f'✅ Usando backup existente: {backup_path}')
            return True
        with tempfile.TemporaryDirectory(prefix='kindle_', dir=str(INPUT_DIR.resolve())) as tmp:
            workspace = Path(tmp)
            if isinstance(item, Path):
                source = item
            elif isinstance(item, tuple) and item[0] == 'modern':
                source = _extract_modern(item[1], workspace)
            else:
                shell = win32com.client.Dispatch('Shell.Application')
                source = _copy_tree(shell, item, workspace)
            if not source.is_file() or not source.stat().st_size:
                raise RuntimeError('My Clippings.txt ausente ou vazio')
            _publish(source, INPUT_FILE)
            _publish(source, backup_path)
        print(f'✅ Backup atualizado em: {backup_path}')
        print(f'✅ Arquivo atualizado no INPUT_DIR: {INPUT_FILE}')
        return True
    except Exception as exc:
        print(f'❌ Erro ao obter arquivo do Kindle: {exc}')
        return False
