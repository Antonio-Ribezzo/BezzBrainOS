"""Call the existing native OpenCode executable without a command shell."""
import os
from pathlib import Path
import shutil
import subprocess
import sys


# File signatures are a format check, not an authenticity/security check.
_MACHO = {b'\xfe\xed\xfa\xce', b'\xce\xfa\xed\xfe', b'\xfe\xed\xfa\xcf',
          b'\xcf\xfa\xed\xfe', b'\xca\xfe\xba\xbe', b'\xbe\xba\xfe\xca',
          b'\xca\xfe\xba\xbf', b'\xbf\xba\xfe\xca'}


def _native(path: Path, platform: str | None = None) -> bool:
    platform = sys.platform if platform is None else platform
    if not path.is_file():
        return False
    try:
        with path.open('rb') as f:
            magic = f.read(4)
        if platform == 'win32':
            return path.suffix.lower() == '.exe' and magic[:2] == b'MZ'
        if not os.access(path, os.X_OK):
            return False
        if platform == 'darwin':
            return magic in _MACHO
        if platform.startswith('linux'):
            return magic == b'\x7fELF'
    except OSError:
        pass
    return False


def find_executable(configured: str | None = None) -> Path:
    platform = sys.platform
    if configured:
        p = Path(os.path.expandvars(configured)).expanduser().resolve()
        if _native(p, platform):
            return p
        raise FileNotFoundError('Configured OpenCode path is not a native executable for this OS. Use --opencode-exe or BEZZ_OPENCODE_EXE with the actual binary, not a script or shim.')
    if platform == 'win32':
        direct = shutil.which('opencode.exe')
        candidates = ([Path(direct)] if direct else []) + [Path.home() / '.opencode' / 'bin' / 'opencode.exe']
        shim = shutil.which('opencode.cmd')
        npm_root = Path(shim).parent / 'node_modules' if shim else None
        if npm_root:
            package = npm_root / '@opencode' / 'cli'
            if package.is_dir():
                candidates.extend(sorted(package.rglob('opencode.exe')))
            scope = npm_root / '@opencode'
            if scope.is_dir():
                for folder in sorted(scope.glob('*win*')):
                    if folder.is_dir():
                        candidates.extend(sorted(folder.rglob('opencode.exe')))
    elif platform == 'darwin' or platform.startswith('linux'):
        direct = shutil.which('opencode')
        candidates = ([Path(direct)] if direct else []) + [Path.home() / '.opencode' / 'bin' / 'opencode', Path.home() / '.local' / 'bin' / 'opencode']
        if direct:
            shim = Path(direct)
            for modules in (shim.parent / 'node_modules', shim.parent.parent / 'lib' / 'node_modules', shim.resolve().parent.parent.parent):
                scope = modules / '@opencode'
                candidates.append(scope / 'cli' / 'bin' / 'opencode')
                if scope.is_dir():
                    for folder in sorted(scope.glob('*darwin*' if platform == 'darwin' else '*linux*')):
                        if folder.is_dir():
                            candidates.append(folder / 'bin' / 'opencode')
    else:
        raise FileNotFoundError('OpenCode discovery supports Windows, macOS and Linux only.')
    for p in candidates:
        if _native(p, platform):
            return p.resolve()
    raise FileNotFoundError('Native OpenCode executable not found. Install the official binary or set BEZZ_OPENCODE_EXE to its full path. Shell/script wrappers are not used.')


def build_command(exe: Path, model: str, agent: str, prompt: str) -> list[str]:
    # The prefix ensures user text beginning with a dash is not a CLI option.
    return [str(exe), 'run', '--agent', agent, '--model', model, 'User request:\n' + prompt]


def execute(exe: Path, workspace: Path, model: str, agent: str, prompt: str) -> int:
    if not (workspace / 'opencode.json').is_file():
        raise FileNotFoundError(f'Missing project configuration: {workspace}')
    if not (workspace / '.opencode' / 'agents' / f'{agent}.md').is_file():
        raise FileNotFoundError(f'Missing agent: {agent} in {workspace}')
    # No shell=True, no user prompt passed through a .cmd shim.
    # Each call starts a new session; no --continue and no auto-approval.
    return subprocess.run(build_command(exe, model, agent, prompt), cwd=workspace,
                          shell=False, stdin=subprocess.DEVNULL).returncode
