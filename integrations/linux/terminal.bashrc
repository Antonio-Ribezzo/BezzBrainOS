# Use the user's regular terminal preferences and the current desktop store.
if [[ -r ~/.bashrc ]]; then
    source ~/.bashrc
fi

bezz() {
    python3 -B "$BEZZ_ROOT/bezz.py" --data "$BEZZ_DATA" "$@"
}
