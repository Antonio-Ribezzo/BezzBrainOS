"""Optional terminal presentation. No provider, network, disk history or core access.
All model text is treated as untrusted display data. Rich's markup and clickable
terminal hyperlinks are disabled. The live pane is transient; only the final
verified response is printed into scrollback.
"""
import os
import sys
import threading
import unicodedata


def clean(text):
    return ''.join(c if c in '\n\t' or (unicodedata.category(c) not in {'Cc','Cf','Cs'} and ord(c)!=127) else '?' for c in str(text))


def can_enhance(plain=False, stdin=None, stdout=None):
    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    return not plain and stdin.isatty() and stdout.isatty() and os.environ.get('TERM','').lower() != 'dumb'


def preview_tail(text, max_chars=3600, max_lines=12):
    """Keep the transient pane bounded; the final answer is never clipped."""
    tail = text[-max_chars:]
    lines = tail.split('\n')
    tail = '\n'.join(lines[-max_lines:])
    return ('… earlier preview omitted …\n' if len(tail)<len(text) else '') + tail


class RichPreview:
    def __init__(self, console=None):
        from rich.console import Console
        self.console = console if console is not None else Console(highlight=False, markup=False)
        self.lock = threading.RLock()
        self.live = None
        self.model = None
        self.text = ''
        self.invalid = False
        self.debug = []

    def _stop(self):
        live, self.live = self.live, None
        if live is not None:
            try:
                live.stop()
            except Exception:
                # Display failure must not change provider/ledger semantics.
                pass

    def _reset(self):
        self._stop()
        self.model = None
        self.text = ''
        self.invalid = False
        self.debug.clear()

    def reset(self):
        with self.lock:
            self._reset()

    def begin(self):
        with self.lock:
            self._reset()
            try:
                from rich.live import Live
                from rich.spinner import Spinner
                self.live = Live(Spinner('dots', text='Working…', style='cyan'), console=self.console,
                                 transient=True, refresh_per_second=8, vertical_overflow='ellipsis',
                                 redirect_stdout=False, redirect_stderr=False)
                self.live.start(refresh=True)
            except Exception:
                self._stop()

    def update(self, model, text):
        from rich.console import Group
        from rich.text import Text
        with self.lock:
            if self.live is None or self.invalid:
                return
            if self.model is not None and (model != self.model or not text.startswith(self.text)):
                self.invalid = True
                try:
                    self.live.update(Text('Preview changed; waiting for verification.',style='dim'))
                except Exception:
                    self._stop()
                return
            self.model, self.text = model, text
            try:
                self.live.update(Group(Text(clean(model)+' | live preview (unverified)', style='dim cyan'),
                                       Text(clean(preview_tail(text)))))
            except Exception:
                self._stop()

    def diagnostic(self, value):
        # Called after event observation, before export verification.
        import json
        with self.lock:
            self.debug.append('[Streaming] '+json.dumps(value,sort_keys=True))

    def _flush_debug(self):
        for item in self.debug:
            print(clean(item),flush=True)
        self.debug.clear()

    def answer(self, text):
        safe = clean(text)
        try:
            from rich.markdown import Markdown
            self.console.print(Markdown(safe, code_theme='monokai', hyperlinks=False))
        except Exception:
            print(safe,flush=True)

    def finish(self, result):
        with self.lock:
            self._stop()
            # Always render the full verified result, once, not the provisional text.
            self.answer(result.text)
            self._flush_debug()
            self._reset()
            return True

    def abort(self):
        with self.lock:
            shown = self.model is not None
            self._stop()
            if shown:
                print('[Preview not verified or saved as a completed turn.]',flush=True)
            self._flush_debug()
            self._reset()

    def banner(self, title):
        from rich.panel import Panel
        from rich.text import Text
        try:
            self.console.print(Panel(Text(clean(title),style='bold cyan'), subtitle='Personal Intelligence Operating System',border_style='cyan'))
        except Exception:
            print(clean(title),flush=True)

    def metadata(self, lines):
        from rich.text import Text
        try:
            self.console.print(Text(clean('\n'.join(lines)),style='dim'))
        except Exception:
            print(clean('\n'.join(lines)),flush=True)


def make_rich(plain=False):
    if not can_enhance(plain):
        return None
    try:
        # Verify the full presentation stack before enabling it.
        from rich.live import Live
        from rich.spinner import Spinner
        from rich.markdown import Markdown
        from rich.panel import Panel
        from rich.text import Text
        from rich.console import Group
        result = RichPreview()
        return result if result.console.is_terminal and not result.console.is_dumb_terminal else None
    except (ImportError, OSError, RuntimeError, ValueError):
        return None


COMMANDS = ('/new','/sessions','/resume','/history','/cloud','/local','/global-local',
            '/global-cloud','/private','/public','/share','/memory','/remember','/memory-search','/memory-find','/memory-ask','/memory-audit','/memory-reaffirm','/memory-show','/memory-edit','/forget','/documents',
            '/document-import','/document-show','/document-meta','/document-refresh','/document-delete','/knowledge-ask','/search','/planner','/drill','/sources','/economics','/skill','/usage','/budget','/models','/weighted-budget','/quota','/quota-windows','/help','/exit')


def command_candidates(before_cursor):
    """Complete only command names, never user content or arguments."""
    prefix=before_cursor.lstrip().lower()
    if not prefix:
        return COMMANDS
    if not prefix.startswith('/') or any(c.isspace() for c in prefix):
        return ()
    return tuple(cmd for cmd in COMMANDS if cmd.startswith(prefix))


def make_history():
    from prompt_toolkit.history import InMemoryHistory
    class SessionHistory(InMemoryHistory):
        def append_string(self, string):
            if string.strip() and not string.lstrip().startswith('/'):
                super().append_string(string)
    return SessionHistory()


class TerminalInput:
    """Readline-like input, optional. A new editor/history per conversation.
    No file history, auto-suggestion, external editor, or shell shortcuts.
    """
    def __init__(self, plain=False):
        self.enabled=can_enhance(plain)
        self.session=None
        self.key=None
        if self.enabled:
            try:
                import prompt_toolkit  # noqa: F401
            except ImportError:
                self.enabled=False

    def _build(self):
        from prompt_toolkit import PromptSession
        from prompt_toolkit.completion import Completer, Completion
        from prompt_toolkit.formatted_text import FormattedText
        class Commands(Completer):
            def get_completions(self, document, complete_event):
                if document.text_after_cursor:
                    return
                prefix=document.text_before_cursor.lstrip()
                for name in command_candidates(document.text_before_cursor):
                    yield Completion(name, start_position=-len(prefix))
        return PromptSession(history=make_history(),completer=Commands(), complete_while_typing=False,
                             multiline=False, enable_system_prompt=False,enable_open_in_editor=False,
                             reserve_space_for_menu=4, auto_suggest=None,
                             bottom_toolbar=FormattedText([('class:bottom-toolbar',' Tab: commands  ↑↓: history  Ctrl+C: cancel  /help: help ')]))

    def clear(self):
        self.key=None
        self.session=None

    def read(self, key):
        if not self.enabled:
            return input('\nYou > ')
        if self.session is None or key!=self.key:
            try:
                self.session=self._build()
                self.key=key
            except (ImportError,OSError,RuntimeError,ValueError):
                self.enabled=False
                self.clear()
                return input('\nYou > ')
        # Do not retry if the editor fails after receiving input.
        return self.session.prompt([('bold ansicyan','You > ')])
