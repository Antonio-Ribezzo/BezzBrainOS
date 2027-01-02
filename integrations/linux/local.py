"""Offline desktop operations shared with the existing BezzBrainOS core."""
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from bezzbrainos.cli import LEGACY
from bezzbrainos.ide_bridge import dispatch
from bezzbrainos.runtime.core import Core
from bezzbrainos.storage.migration import exclusive_runtime

DATA_HOME = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
CONFIG_HOME = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
DEFAULT_DATA = DATA_HOME / "bezzbrainos" / "data"
THEME_FILE = CONFIG_HOME / "bezzbrainos" / "theme"
LOCAL_OPERATIONS = frozenset({
    "memory_catalog", "memory_add", "memory_edit", "memory_delete",
    "planner_preview", "document_import", "document_search",
})


class Store:
    def __init__(self, path):
        self.path = path.expanduser().resolve()
        if self.path == LEGACY.resolve():
            raise ValueError("Scegli un archivio BezzBrainOS. Importa prima i dati legacy.")
        if self.path.is_dir() and not (self.path / "conversations.sqlite3").is_file():
            raise ValueError("L'archivio selezionato esiste ma manca conversations.sqlite3.")

    def call(self, operation, **fields):
        if operation not in LOCAL_OPERATIONS:
            raise ValueError("Operazione non disponibile nel desktop offline.")
        with exclusive_runtime(self.path.parent):
            self.path.mkdir(mode=0o700, exist_ok=True)
            return dispatch(Core(self.path, None), {"op": operation, **fields})


def load_theme(path):
    try:
        mode = path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        return "light"
    return mode if mode in {"light", "dark"} else "light"


def save_theme(path, mode):
    if mode not in {"light", "dark"}:
        raise ValueError("Tema sconosciuto.")
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(mode + "\n")
            handle.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
