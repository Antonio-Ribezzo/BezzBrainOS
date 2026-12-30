"""Best-effort live preview from the existing local OpenCode event API.

The CLI run remains the only inference request and final source of truth.
This reader never sends prompts, modifies sessions, or exports credentials.
"""
import json
import subprocess
import threading

MAX_TEXT = 200_000
MAX_FRAME = 1_000_000


def event_frames(lines):
    """Accept raw SSE frames and JSONL output from the CLI API adapter."""
    data = []
    size = 0
    for line in lines:
        line = line.rstrip('\r\n')
        if len(line) > MAX_FRAME:
            raise ValueError('Live event frame too large.')
        if line.startswith('data:'):
            value = line[5:].removeprefix(' ')
            size += len(value)
            if size > MAX_FRAME:
                raise ValueError('Live event frame too large.')
            data.append(value)
        elif not line and data:
            try:
                yield json.loads('\n'.join(data))
            except json.JSONDecodeError:
                pass
            data.clear()
            size = 0
        elif line.startswith('{') and not data:
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                pass


class LivePreview:
    """Bind only to the session AND message identified by the actual CLI run.

    A small transient pre-bind queue handles event/CLI scheduling races. No
    unmatched content is shown or written to disk; discard it at bind/stop.
    """
    def __init__(self, on_text):
        self.on_text = on_text
        self.lock = threading.Lock()
        self.session = None
        self.message = None
        self.stopped = False
        self.parts = {}
        self.seen = set()
        self.ended = set()
        self.delta_updates = 0
        self.text_frames = 0
        self.matched_frames = 0
        self.early_replayed = 0
        self.early_dropped = 0
        self.pending = []
        self.pending_chars = 0

    def bind(self, session, message):
        if not isinstance(session, str) or not session or not isinstance(message, str) or not message:
            return
        with self.lock:
            if self.stopped:
                return
            if self.session is None:
                self.session = session
                self.message = message
                pending, self.pending = self.pending, []
                self.pending_chars = 0
                for kind, data, event_id in pending:
                    if data.get('sessionID') == session and data.get('assistantMessageID') == message:
                        self.early_replayed += 1
                        self._accept(kind, data, event_id)
            elif self.session != session or self.message != message:
                self.stopped = True

    def stop(self):
        with self.lock:
            self.stopped = True
            self.parts.clear()
            self.seen.clear()
            self.ended.clear()
            self.pending.clear()
            self.pending_chars = 0

    def event(self, event):
        if not isinstance(event, dict):
            return
        kind, data = event.get('type'), event.get('data')
        if kind not in {'session.text.delta', 'session.text.ended'} or not isinstance(data, dict):
            return
        with self.lock:
            self.text_frames += 1
            if self.stopped:
                return
            session, message, ordinal = data.get('sessionID'), data.get('assistantMessageID'), data.get('ordinal')
            event_id = event.get('id')
            field = 'delta' if kind.endswith('.delta') else 'text'
            text = data.get(field)
            if not all(isinstance(v, str) and 0 < len(v) <= 256 for v in (session, message)) or type(ordinal) is not int or not isinstance(text, str):
                return
            if not isinstance(event_id, str) or len(event_id) > 256:
                event_id = None
            if self.session is None:
                if len(self.pending) >= 128 or self.pending_chars + len(text) > 65536:
                    self.early_dropped += 1
                    return
                self.pending.append((kind, {'sessionID':session,'assistantMessageID':message,'ordinal':ordinal,field:text}, event_id))
                self.pending_chars += len(text)
                return
            self._accept(kind, data, event_id)

    def _accept(self, kind, data, event_id):
        if self.stopped or data.get('sessionID') != self.session or data.get('assistantMessageID') != self.message:
            return
        self.matched_frames += 1
        if event_id is not None and event_id in self.seen:
            return
        key = (self.message, data['ordinal'])
        if self.parts and key not in self.parts:
            self.stopped = True
            return
        text = data['delta' if kind.endswith('.delta') else 'text']
        if key in self.ended:
            return
        proposed = self.parts.get(key, '') + text if kind.endswith('.delta') else text
        if len(proposed) > MAX_TEXT or len(self.seen) >= 100_000:
            self.stopped = True
            return
        if event_id is not None:
            self.seen.add(event_id)
        if kind.endswith('.ended'):
            self.ended.add(key)
        else:
            self.delta_updates += 1
        self.parts[key] = proposed
        if kind.endswith('.delta'):
            self.on_text(proposed)


class LiveObserver:
    """Listen on the same default service as opencode run, with no new auth."""
    def __init__(self, exe, workspace, preview):
        self.preview = preview
        self.proc = None
        self.worker = None
        self.ready = threading.Event()
        self.frames = 0
        self.state = "starting"
        self.signal = False
        # Request only text events. All unrelated sessions are discarded, not logged.
        try:
            self.proc = subprocess.Popen(
                [str(exe), 'api', 'GET', '/api/event?types=session.text.delta&types=session.text.ended', '-H', 'accept: text/event-stream'],
                cwd=workspace, shell=False, stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                encoding='utf-8-sig', errors='strict', bufsize=1,
            )
        except OSError:
            self.state = "spawn_failed"
            return
        self.worker = threading.Thread(target=self._read, daemon=True)
        self.worker.start()
        # Prefer an established subscription, but never block inference indefinitely.
        self.ready.wait(3.0)
        self.signal = self.frames > 0

    def _read(self):
        try:
            for event in event_frames(iter(lambda: self.proc.stdout.readline(MAX_FRAME + 2), '')):
                self.frames += 1
                self.state = "receiving"
                self.ready.set()
                self.preview.event(event)
        except (OSError, UnicodeError, ValueError):
            self.state = "read_error"  # Final CLI reply remains authoritative.
        finally:
            if self.state != "read_error":
                self.state = "ended"
            self.ready.set()

    def close(self):
        self.preview.stop()
        if self.proc is None:
            return
        try:
            if self.proc.poll() is None:
                self.proc.kill()
            self.proc.wait(timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            # Never discard a completed model reply solely for an observer failure.
            return
        if self.worker is not None:
            self.worker.join(timeout=2)
        if self.worker is None or not self.worker.is_alive():
            self.proc.stdout.close()
