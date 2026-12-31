import contextlib
import importlib.util
import io
import os
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
from bezzbrainos.ui.terminal_ui import (clean, can_enhance, command_candidates, preview_tail,
                         TerminalInput, RichPreview, make_rich, make_history, COMMANDS)
from bezzbrainos.cli import ask_and_render, HELP
from bezzbrainos.runtime.core import TurnResult

HAS_RICH = importlib.util.find_spec('rich') is not None
HAS_EDITOR = importlib.util.find_spec('prompt_toolkit') is not None


class TerminalBasics(unittest.TestCase):
    def test_plain_flag_and_non_tty(self):
        tty=Mock();tty.isatty.return_value=True
        pipe=Mock();pipe.isatty.return_value=False
        self.assertFalse(can_enhance(True,tty,tty))
        self.assertFalse(can_enhance(False,pipe,tty))
        self.assertFalse(can_enhance(False,tty,pipe))
        self.assertIsNone(make_rich(True))

    def test_dumb_terminal(self):
        tty=Mock();tty.isatty.return_value=True
        with patch.dict(os.environ,{'TERM':'dumb'}):
            self.assertFalse(can_enhance(False,tty,tty))

    def test_command_completion_only_names(self):
        self.assertEqual(command_candidates('/we'),('/weighted-budget',))
        self.assertEqual(command_candidates(' /CLO'),('/cloud',))
        self.assertEqual(command_candidates(''),COMMANDS)
        self.assertEqual(command_candidates('/remember goals '),())
        self.assertEqual(command_candidates('ordinary prompt'),())
        self.assertTrue(all(c in HELP for c in COMMANDS))

    def test_preview_tail_is_bounded_and_labeled(self):
        text='a'*10000+'\n'+'\n'.join(str(n) for n in range(50))
        result=preview_tail(text)
        self.assertIn('earlier preview omitted',result)
        self.assertTrue(result.endswith('49'))
        self.assertLessEqual(len(result.splitlines()),13)
        self.assertEqual(preview_tail('short'),'short')
        self.assertLess(len(preview_tail('x'*20000)),3650)

    def test_clean_external_control_codes(self):
        self.assertNotIn('\x1b',clean('\x1b]8;;https://example.org\x07'))
        self.assertNotIn('\u202e',clean('x\u202ey'))
        self.assertIn('\n\t',clean('x\n\ty'))

    def test_standard_input_fallback(self):
        editor=TerminalInput(True)
        with patch('builtins.input',return_value='3*57?') as read:
            self.assertEqual(editor.read('id'),'3*57?')
            read.assert_called_once()

    def test_editor_resets_when_session_changes(self):
        editor=TerminalInput(True);editor.enabled=True
        a=Mock();b=Mock();a.prompt.return_value='one';b.prompt.return_value='two'
        with patch.object(editor,'_build',side_effect=[a,b]) as build:
            self.assertEqual(editor.read('a'),'one')
            self.assertEqual(editor.read('a'),'one')
            self.assertEqual(editor.read('b'),'two')
            self.assertEqual(build.call_count,2)
        editor.clear();self.assertIsNone(editor.session)

    def test_editor_init_failure_fallback_once(self):
        editor=TerminalInput(True);editor.enabled=True
        with patch.object(editor,'_build',side_effect=ImportError),patch('builtins.input',return_value='safe') as read:
            self.assertEqual(editor.read('id'),'safe');read.assert_called_once()
        self.assertFalse(editor.enabled)

    def test_input_failure_does_not_replay(self):
        editor=TerminalInput(True);editor.enabled=True
        session=Mock();session.prompt.side_effect=RuntimeError('test')
        with patch.object(editor,'_build',return_value=session),patch('builtins.input') as plain:
            with self.assertRaises(RuntimeError):editor.read('id')
            plain.assert_not_called()

    def test_no_rich_import_falls_back(self):
        with patch('bezzbrainos.ui.terminal_ui.can_enhance',return_value=True),patch('bezzbrainos.ui.terminal_ui.RichPreview',side_effect=ImportError):
            self.assertIsNone(make_rich())


@unittest.skipUnless(HAS_EDITOR,'Optional prompt-toolkit not installed')
class EditorTests(unittest.TestCase):
    def test_session_memory_only_no_commands(self):
        history=make_history()
        history.append_string('first normal prompt')
        history.append_string('/share restricted text')
        history.append_string('  /remember goals private example')
        history.append_string('')
        history.append_string('second normal prompt')
        self.assertEqual(history.get_strings(),['first normal prompt','second normal prompt'])
        self.assertEqual(make_history().get_strings(),[])


@unittest.skipUnless(HAS_RICH,'Optional Rich not installed')
class RichTests(unittest.TestCase):
    def setup_preview(self):
        from rich.console import Console
        buf=io.StringIO()
        return RichPreview(Console(file=buf,width=80,color_system=None,force_terminal=False)),buf

    def test_markdown_table_code_and_controls(self):
        preview,buf=self.setup_preview()
        preview.answer('# Heading\n\n**bold**\n\n| A | B |\n|---|---|\n| one | two |\n\n```python\nprint(123)\n```\n\n[reference](https://example.org)\n\n\x1b[2J')
        result=buf.getvalue()
        self.assertIn('Heading',result);self.assertIn('bold',result)
        self.assertNotIn('**bold**',result);self.assertIn('one',result);self.assertIn('two',result)
        self.assertIn('print(123)',result);self.assertNotIn('\x1b',result)

    def test_live_update_and_final_once(self):
        preview,buf=self.setup_preview();live=Mock();preview.live=live
        preview.update('luna','partial');preview.update('luna','partial longer')
        self.assertEqual(live.update.call_count,2)
        self.assertTrue(preview.finish(TurnResult('verified final','luna',1)))
        live.stop.assert_called_once()
        self.assertEqual(buf.getvalue().count('verified final'),1)
        self.assertNotIn('partial',buf.getvalue());self.assertIsNone(preview.live)

    def test_mismatch_and_cancel(self):
        preview,buf=self.setup_preview();live=Mock();preview.live=live
        preview.update('luna','a');preview.update('luna','changed');preview.update('luna','later')
        self.assertTrue(preview.invalid);self.assertEqual(live.update.call_count,2)
        logs=io.StringIO()
        with contextlib.redirect_stdout(logs):preview.abort()
        self.assertIn('not verified or saved',logs.getvalue());live.stop.assert_called_once()
        self.assertNotIn('changed',buf.getvalue());self.assertIsNone(preview.model)

    def test_failed_live_renderer_preserves_final(self):
        preview,buf=self.setup_preview();preview.live=Mock();preview.live.update.side_effect=OSError('display')
        preview.update('luna','partial');self.assertIsNone(preview.live)
        preview.finish(TurnResult('still complete','luna',1))
        self.assertIn('still complete',buf.getvalue())

    def test_diagnostics_buffer_until_final(self):
        preview,buf=self.setup_preview();logs=io.StringIO()
        with contextlib.redirect_stdout(logs):
            preview.diagnostic({'delta_updates':3})
            self.assertEqual(logs.getvalue(),'')
            preview.finish(TurnResult('answer','luna',1))
        self.assertIn('[Streaming] {"delta_updates": 3}',logs.getvalue())
        self.assertEqual(preview.debug,[])

    def test_core_called_once_and_verified_output(self):
        preview,buf=self.setup_preview();core=Mock()
        core.ask.return_value=TurnResult('verified','python/execution-engine',0)
        ask_and_render(core,'id','3*57?',preview)
        core.ask.assert_called_once_with('id','3*57?')
        self.assertEqual(buf.getvalue().count('verified'),1)
        self.assertIn('0 cloud call(s)',buf.getvalue())


if __name__=='__main__':unittest.main()
