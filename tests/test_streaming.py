import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from bezzbrainos.cli import TerminalPreview, render
from bezzbrainos.runtime.core import TurnResult, make_prompt
from bezzbrainos.providers.model_adapter import OpenCodeAdapter, MODELS, ModelFailure
from bezzbrainos.providers.live_events import LivePreview
from bezzbrainos.providers.streaming import preview_answer, final_answer, run_live


def event(delta, session='ses_ours', message='msg_ours', ordinal=0, eid='x'):
    return {'id':eid, 'type':'session.text.delta','data':{'sessionID':session,'assistantMessageID':message,'ordinal':ordinal,'delta':delta}}


class StreamingTests(unittest.TestCase):
    def test_protocol_hidden_even_split(self):
        for raw in ('','B','BEZZ_ANSWER_V1','BEZZ_ROUTE_V1 {"tier":"sol"}','PAIOS_TOOL_V1 {','BEZZ_ANSWER_V1 P','BEZZ_ANSWER_V1 PAIOS_TOOL_V1 {}','BEZZ_ANSWER_V1 BEZZ_ROUTE_V1 {}',' {"tier":"sol"}'):
            self.assertIsNone(preview_answer(raw),raw)
        self.assertEqual(preview_answer('BEZZ_ANSWER_V1 Hello world'),'Hello world')
    def test_whitespace_delimited_marker_streams_without_exposing_controls(self):
        for sep in (' ', '\n', '\r\n', '\t'):
            with self.subTest(sep=sep):
                self.assertEqual(preview_answer('BEZZ_ANSWER_V1'+sep+'Hello'), 'Hello')
                self.assertEqual(final_answer('BEZZ_ANSWER_V1'+sep+'Hello'), 'Hello')
                self.assertIsNone(preview_answer('BEZZ_ANSWER_V1'+sep+'BEZZ_ROUTE_V2 {}'))
                self.assertIsNone(preview_answer('BEZZ_ANSWER_V1'+sep+'PAIOS_TOOL_V1 {}'))
        self.assertIsNone(preview_answer('BEZZ_ANSWER_V1Extra'))
    def test_final_marker_stripped_and_plain_compatible(self):
        self.assertEqual(final_answer('BEZZ_ANSWER_V1 Hello world. '),'Hello world.')
        self.assertEqual(final_answer('Plain answer.'),'Plain answer.')
        with self.assertRaises(ValueError):final_answer('BEZZ_ANSWER_V1 PAIOS_TOOL_V1 {}')
        self.assertIn('BEZZ_ANSWER_V1',make_prompt('Explain MVC.',[],[])[0])
    def test_only_bound_session_message_and_part(self):
        updates=[];p=LivePreview(updates.append)
        p.event(event('Before binding',session='ses_other'))
        p.bind('ses_ours','msg_ours')
        p.event(event('Other session',session='ses_other'))
        p.event(event('Other message',message='msg_other'))
        p.event(event('BEZZ_ANSWER_V1 Hello',eid='a'))
        p.event(event('BEZZ_ANSWER_V1 Hello',eid='a'))
        p.event(event(' world',eid='b'))
        p.event(event('Other part',ordinal=1,eid='c'))
        p.event(event('Late',eid='d'))
        self.assertEqual(updates,['BEZZ_ANSWER_V1 Hello','BEZZ_ANSWER_V1 Hello world'])
    def test_early_marked_deltas_replayed_only_for_bound_message(self):
        updates=[];p=LivePreview(updates.append)
        p.event(event('Unrelated content',session='ses_other',eid='other'))
        p.event(event('Wrong message',message='msg_other',eid='wrong'))
        p.event(event('BEZZ_ANS',eid='a'))
        p.event(event('WER_V1 Hello',eid='b'))
        self.assertEqual(updates,[])
        p.bind('ses_ours','msg_ours')
        self.assertEqual(updates,['BEZZ_ANS','BEZZ_ANSWER_V1 Hello'])
        self.assertEqual(p.early_replayed,2)
        self.assertEqual(p.matched_frames,2)
        self.assertFalse(p.pending)
        p.event(event(' world',eid='c'))
        self.assertEqual(updates[-1],'BEZZ_ANSWER_V1 Hello world')
    def test_early_queue_bounded_and_cleared_on_stop(self):
        p=LivePreview(lambda _:self.fail('No binding'))
        for i in range(150):p.event(event('x',eid=str(i)))
        self.assertEqual(len(p.pending),128)
        self.assertEqual(p.early_dropped,22)
        p.stop();p.bind('ses_ours','msg_ours')
        self.assertEqual(p.pending,[])
        self.assertEqual(p.pending_chars,0)
    def test_partial_marker_and_control_not_shown(self):
        displayed=[]
        def safe(raw):
            value=preview_answer(raw)
            if value is not None:displayed.append(value)
        p=LivePreview(safe)
        p.event(event('BEZZ_ROUTE_',eid='a'))
        p.event(event('V1 {"tier":"sol"}',eid='b'))
        p.bind('ses_ours','msg_ours')
        self.assertEqual(displayed,[])
    def test_invalid_early_frames_ignored(self):
        p=LivePreview(lambda _:self.fail('Unexpected frame'))
        p.event(event('x'*65537));p.event(event('x',message=''));p.event(event('x',ordinal='0'))
        self.assertEqual(p.pending,[])
        self.assertEqual(p.early_dropped,1)
    def test_terminal_uses_verified_suffix_no_duplicate(self):
        buf=io.StringIO();p=TerminalPreview()
        with contextlib.redirect_stdout(buf):
            p.update('luna','Hello');p.update('luna','Hello wor');render(TurnResult('Hello world.','luna',2,('luna',)),p)
        self.assertEqual(buf.getvalue().count('Hello world.'),1)
        self.assertIn('live preview (unverified)',buf.getvalue())
    def test_terminal_mismatch_and_cancel(self):
        buf=io.StringIO();p=TerminalPreview()
        with contextlib.redirect_stdout(buf):
            p.update('luna','Wrong');render(TurnResult('Right','luna',2),p)
            p.update('luna','Partial');p.abort();render(TurnResult('Next','luna',1),p)
        self.assertIn('Verified answer follows',buf.getvalue());self.assertIn('Right',buf.getvalue());self.assertIn('not verified or saved',buf.getvalue())
    def test_control_sequences_sanitized(self):
        p=TerminalPreview();buf=io.StringIO()
        with contextlib.redirect_stdout(buf):p.update('luna','Hello\x1b[2J');p.abort()
        self.assertNotIn('\x1b',buf.getvalue())
    def test_real_subprocess_preview_before_final(self):
        real=subprocess.Popen
        with tempfile.TemporaryDirectory() as tmp:
            gate=Path(tmp)/'bound';seen=Path(tmp)/'seen'
            start={'type':'step_start','sessionID':'ses_ours','part':{'messageID':'msg_ours'}}
            end={'type':'text','sessionID':'ses_ours','part':{'messageID':'msg_ours','text':'BEZZ_ANSWER_V1 Hello world'}}
            obs=('import time; from pathlib import Path\n'+f'gate=Path({str(gate)!r})\n'+'print(\'{"type":"server.connected"}\',flush=True)\nwhile not gate.exists(): time.sleep(.01)\n'+f'print({json.dumps(event("BEZZ_ANSWER_V1 Hello"))!r},flush=True)\n'+'time.sleep(5)\n')
            cli=('import time; from pathlib import Path\n'+f'seen=Path({str(seen)!r})\nprint({json.dumps(start)!r},flush=True)\n'+'deadline=time.monotonic()+3\nwhile not seen.exists() and time.monotonic()<deadline: time.sleep(.01)\n'+f'print({json.dumps(end)!r},flush=True)\n'+'raise SystemExit(0 if seen.exists() else 1)\n')
            commands=[];updates=[];old_bind=LivePreview.bind
            def bind(p,s,m):old_bind(p,s,m);gate.touch()
            def spawn(args,**kw):
                commands.append(args[1]);return real([sys.executable,'-u','-c',obs if args[1]=='api' else cli],**kw)
            def on_text(t):updates.append(t);seen.touch()
            with patch('subprocess.Popen',side_effect=spawn),patch.object(LivePreview,'bind',bind):
                result=run_live(['opencode','run'],Path(tmp),on_text,timeout=8)
            self.assertEqual(result.returncode,0);self.assertEqual(commands,['api','run']);self.assertEqual(updates,['BEZZ_ANSWER_V1 Hello']);self.assertIn('Hello world',result.stdout)
            self.assertEqual(result.stream_diagnostics['marked_preview_updates'],1)
            self.assertTrue(result.stream_diagnostics['ready_event'])
    def test_observer_failure_still_single_cli_run(self):
        real=subprocess.Popen;commands=[]
        def spawn(args,**kw):
            commands.append(args[1]);script='raise SystemExit(1)' if args[1]=='api' else 'print(\'{"type":"step_start","sessionID":"ses_ours","part":{"messageID":"msg_ours"}}\')'
            return real([sys.executable,'-u','-c',script],**kw)
        with tempfile.TemporaryDirectory() as tmp,patch('subprocess.Popen',side_effect=spawn):
            result=run_live(['opencode','run'],Path(tmp),lambda t:self.fail('Unexpected preview'),timeout=5)
        self.assertEqual(result.returncode,0);self.assertEqual(commands,['api','run'])
        self.assertEqual(result.stream_diagnostics['marked_preview_updates'],0)
        self.assertFalse(result.stream_diagnostics['ready_event'])
    def test_adapter_verifies_after_live_and_does_not_retry(self):
        root=Path(__file__).resolve().parents[1]/'cloud-workspace';prompt='BezzBrainOS example';model=MODELS['luna'];session='ses_ours';raw='BEZZ_ANSWER_V1 Hello world'
        events=[{'type':'step_start','sessionID':session,'part':{'id':'p1','messageID':'m'}},{'type':'text','sessionID':session,'part':{'id':'p2','messageID':'m','text':raw}},{'type':'step_finish','sessionID':session,'part':{'id':'p3','messageID':'m','reason':'stop','tokens':{'input':100,'output':20,'reasoning':0,'cache':{'read':0,'write':0}}}}]
        info={'providerID':'openai','id':model.split('/')[1]};export={'info':{'id':session,'agent':'direct-answer','outcome':'succeeded','model':info},'messages':[{'type':'user','text':prompt,'files':[]},{'type':'assistant','agent':'direct-answer','finish':'stop','model':info,'content':[{'type':'text','text':raw}]}]}
        updates=[];diagnostics=[];adapter=OpenCodeAdapter(root,on_preview=lambda m,t:updates.append((m,t)),on_stream_debug=diagnostics.append)
        def live(a,w,callback):
            callback('BEZZ_ANSWER_V1');callback('BEZZ_ANSWER_V1 Hello');return subprocess.CompletedProcess([],0,'\n'.join(map(json.dumps,events)))
        with patch('bezzbrainos.providers.model_adapter.find_executable',return_value=Path('opencode.exe')),patch('bezzbrainos.providers.model_adapter.run_live',side_effect=live) as r,patch('bezzbrainos.providers.model_adapter.subprocess.run',return_value=subprocess.CompletedProcess([],0,json.dumps(export))) as ex:
            self.assertEqual(adapter(model,prompt).text,raw);self.assertEqual(updates,[(model,'Hello')]);r.assert_called_once();ex.assert_called_once()
            self.assertEqual(diagnostics,[{'final_marked_answer':True,'final_control_frame':False}])
        export['messages'][0]['text']='truncated'
        with patch('bezzbrainos.providers.model_adapter.find_executable',return_value=Path('opencode.exe')),patch('bezzbrainos.providers.model_adapter.run_live',side_effect=live) as r,patch('bezzbrainos.providers.model_adapter.subprocess.run',return_value=subprocess.CompletedProcess([],0,json.dumps(export))):
            with self.assertRaises(ModelFailure):adapter(model,prompt)
            r.assert_called_once()

class RepositoryIsolationTests(unittest.TestCase):
    def test_only_pinned_config_copied(self):
        from bezzbrainos.cli import prepare_cloud_workspace
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'repo'/'cloud-workspace';dest=root/'runtime'
            shutil.copytree(Path(__file__).resolve().parents[1]/'cloud-workspace',source)
            (source/'private.txt').write_text('not copied')
            (source.parent/'.git').mkdir()
            self.assertEqual(prepare_cloud_workspace(source,dest),dest.resolve())
            self.assertEqual(sorted(str(p.relative_to(dest)).replace('\\','/') for p in dest.rglob('*') if p.is_file()),['.opencode/agents/direct-answer.md','opencode.json'])
            with self.assertRaises(ValueError):prepare_cloud_workspace(source,source.parent/'runtime')
