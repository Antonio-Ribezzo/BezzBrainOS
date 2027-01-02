#!/bin/sh
set -eu

export LANG=C.UTF-8
export LC_ALL=C.UTF-8
setxkbmap -layout it

desktop=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)
openbox --config-file "$desktop/live-openbox.xml" &
wm=$!
trap 'kill "$wm" 2>/dev/null || true' EXIT

python3 -B "$desktop/desktop.py" --system-session
