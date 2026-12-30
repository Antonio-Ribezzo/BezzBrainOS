#!/bin/sh
# Explicit, one-time POSIX setup. Does not install OpenCode or initialize data.
set -eu
root=$(CDPATH= cd -- "$(dirname "$0")" && pwd -P)
case ${1:-} in '') rich=yes;; --plain) rich=no;; *) echo 'Usage: sh setup.sh [--plain]' >&2; exit 2;; esac
[ "$#" -le 1 ] || exit 2
cd "$root"
if [ ! -e .venv ]; then
    python=${PYTHON:-python3}
    "$python" -c 'import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)' || { echo 'Install Python 3.12+ or set PYTHON.' >&2; exit 1; }
    "$python" -m venv .venv
fi
[ -x .venv/bin/python ] || { echo 'Existing .venv is not a POSIX environment. Keep it separately and create a local environment.' >&2; exit 1; }
.venv/bin/python -c 'import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)' || { echo 'Existing .venv requires Python 3.12+.' >&2; exit 1; }
if [ "$rich" = yes ]; then
    .venv/bin/python -m pip install -r requirements-terminal.txt
fi
chmod +x bezz setup.sh
.venv/bin/python -B -m unittest -q
printf '\nSetup complete. For a NEW installation: ./bezz --init\nFor existing data: ./bezz --status (do not reinitialize).\nLaunch: ./bezz\n'
