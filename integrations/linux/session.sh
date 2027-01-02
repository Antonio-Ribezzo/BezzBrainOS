#!/bin/sh
# Entry point for startx inside a provisioned test guest.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
openbox &
wm=$!
trap 'kill "$wm" 2>/dev/null || true' EXIT
python3 -B "$here/desktop.py"
