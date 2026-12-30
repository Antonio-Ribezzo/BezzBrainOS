"""Call the existing native OpenCode executable without a command shell."""
import os
from pathlib import Path
import shutil
import subprocess


def _native(path: Path) -> bool:
    if not path.is_file() or path.suffix.lower() != '.exe':
        return False
    try:
        with path.open('rb') as f:
            return f.read(2) == b'MZ'
    except OSError:
        return False


def find_executable(configured: str | None = None) -> Path:
    if configured:
        p = Path(os.path.expandvars(configured)).expanduser().resolve()
        if _native(p):
            return p
        raise FileNotFoundError('Configured opencode_exe is not a native Windows .exe.')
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
    for p in candidates:
        if _native(p):
            return p.resolve()
    raise FileNotFoundError('Native OpenCode executable not found. Set opencode_exe in config.json to its full .exe path. No .cmd shell fallback is used.')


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
