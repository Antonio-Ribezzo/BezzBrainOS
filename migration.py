"""One-time SQLite snapshot import. No changes to the legacy installation."""
from pathlib import Path
from contextlib import closing, contextmanager
import sqlite3, shutil, tempfile, os

DB_NAMES = ('conversations.sqlite3', 'knowledge.sqlite3')

def copy_legacy(source: Path, destination: Path):
    source, destination = source.resolve(), destination.resolve()
    if destination.exists():
        raise ValueError('Data directory already exists. Import refused; no overwrite.')
    if not (source / DB_NAMES[0]).is_file():
        raise ValueError('Legacy conversations.sqlite3 not found. Use the actual database directory.')
    if source == destination or source in destination.parents:
        raise ValueError('Destination must be separate from legacy data.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix='.bezz-import-', dir=destination.parent))
    try:
        copied = []
        for name in DB_NAMES:
            src = source / name
            if not src.is_file():
                continue
            with closing(sqlite3.connect(src.as_uri()+'?mode=ro', uri=True, timeout=5)) as old, closing(sqlite3.connect(stage/name)) as new:
                old.backup(new)
                if new.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                    raise ValueError('Imported database failed integrity_check.')
            copied.append(name)
        (stage/'IMPORT.txt').write_text('SQLite snapshot; legacy files unchanged. Imported: '+', '.join(copied)+'\n', encoding='utf-8')
        if destination.exists():
            raise ValueError('Destination appeared during import. Refusing overwrite.')
        stage.rename(destination)
        return copied
    finally:
        if stage.exists():
            shutil.rmtree(stage)

@contextmanager
def exclusive_runtime(root: Path):
    """OS-released advisory lock for one new-core process at a time."""
    root.mkdir(parents=True, exist_ok=True)
    with (root/'.bezz.lock').open('a+b') as handle:
        handle.seek(0,2)
        if handle.tell()==0:
            handle.write(b'0'); handle.flush()
        handle.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError('Another BezzBrainOS process is using this data directory.') from exc
        try:
            yield
        finally:
            handle.seek(0)
            if os.name=='nt':
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)
