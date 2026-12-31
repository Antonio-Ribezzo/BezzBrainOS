"""Best-effort live preview; the verified CLI transcript remains authoritative.
An explicit answer marker is required before displaying any incremental text.
No extra inference, no HTTP server of our own, no tool execution.
"""
import json
import queue
import subprocess
import threading
import time
from bezzbrainos.providers.live_events import LiveObserver, LivePreview

ANSWER_MARKER = 'BEZZ_ANSWER_V1'
CONTROL = ('BEZZ_ROUTE_V1', 'BEZZ_ROUTE_V2', 'PAIOS_TOOL_V1', 'BEZZ_ANSWER_V1')
MAX_OUTPUT = 2_000_000


def preview_answer(raw):
    """Return displayable marked prose, or None for incomplete/control frames."""
    raw = raw.lstrip()
    if not raw.startswith(ANSWER_MARKER) or len(raw) <= len(ANSWER_MARKER) or raw[len(ANSWER_MARKER)] not in " \t\r\n":
        return None
    body = raw[len(ANSWER_MARKER):].lstrip()
    if not body or any(p.startswith(body) or body.startswith(p) for p in CONTROL):
        return None
    return body


def final_answer(raw):
    """Allow legacy plain answers, but never treat nested control frames as prose."""
    raw = raw.strip()
    if raw.startswith('BEZZ_ANSWER_V1'):
        body = preview_answer(raw)
        if body is None:
            raise ValueError('Invalid ordinary-answer envelope.')
        return body.strip()
    return raw


def run_live(args, workspace, on_text, timeout=120, cancel_event=None):
    """Observe the existing local OpenCode event service; run exactly one model command.
    CLI events are read in parallel with SSE, with a bounded total and deadline.
    On observer failure, continue to the verified final answer without a retry.
    """
    if cancel_event is not None and cancel_event.is_set():
        raise KeyboardInterrupt
    start = time.monotonic()
    delivered = 0
    def notify(raw):
        nonlocal delivered
        if preview_answer(raw) is not None:
            delivered += 1
        on_text(raw)
    preview = LivePreview(notify)
    observer = LiveObserver(args[0], workspace, preview)
    subscription_ms = round((time.monotonic()-start)*1000)
    proc = None
    reader = None
    stopped = threading.Event()
    events = queue.Queue(maxsize=32)
    lines = []
    total = 0

    def enqueue(item):
        while not stopped.is_set():
            try:
                events.put(item, timeout=.1)
                return
            except queue.Full:
                pass

    def read():
        try:
            for line in iter(lambda: proc.stdout.readline(MAX_OUTPUT+1), ''):
                enqueue(line)
                if stopped.is_set():
                    break
        except (OSError, UnicodeError) as exc:
            enqueue(exc)
        finally:
            enqueue(None)

    try:
        if cancel_event is not None and cancel_event.is_set():
            raise KeyboardInterrupt
        proc = subprocess.Popen(args, cwd=workspace, shell=False, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                encoding='utf-8-sig', errors='strict', bufsize=1)
        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        while True:
            if cancel_event is not None and cancel_event.is_set():
                raise KeyboardInterrupt
            remaining = timeout-(time.monotonic()-start)
            if remaining <= 0:
                raise subprocess.TimeoutExpired(args[:2], timeout)
            try:
                line = events.get(timeout=min(.1, remaining))
            except queue.Empty:
                continue
            if line is None:
                break
            if isinstance(line, Exception):
                raise line
            total += len(line)
            if total > MAX_OUTPUT:
                raise ValueError('OpenCode output exceeds safety limit.')
            lines.append(line)
            if not line.strip():
                continue
            event = json.loads(line)
            if not isinstance(event, dict):
                raise ValueError('Invalid CLI event.')
            kind = event.get('type')
            if kind not in {'step_start','step_finish','text','reasoning'}:
                raise ValueError('Unexpected CLI event.')
            if kind == 'step_start':
                preview.bind(event.get('sessionID'), event.get('part', {}).get('messageID'))
            elif kind in {'text','step_finish'}:
                # No further partial text after completion of the CLI text event.
                preview.stop()
        remaining = max(.01, timeout-(time.monotonic()-start))
        code = proc.wait(timeout=remaining)
        result = subprocess.CompletedProcess(args, code, ''.join(lines))
        result.stream_diagnostics = {
            'subscription_ms': subscription_ms, 'ready_event': observer.signal,
            'observer_state': observer.state, 'event_frames': observer.frames,
            'text_frames': preview.text_frames, 'matched_frames': preview.matched_frames,
            'early_replayed': preview.early_replayed, 'early_dropped': preview.early_dropped,
            'delta_updates': preview.delta_updates, 'marked_preview_updates': delivered,
        }
        return result
    finally:
        stopped.set()
        preview.stop()
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
            try:
                proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
            if reader is not None:
                reader.join(timeout=2)
            if reader is None or not reader.is_alive():
                proc.stdout.close()
        observer.close()
