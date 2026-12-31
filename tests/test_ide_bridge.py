"""IDE protocol tests with synthetic data; no real providers."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from bezzbrainos.cli import ROOT
from bezzbrainos.ide_bridge import dispatch
from bezzbrainos.runtime.core import Core, Blocked, ContextBoundaryRequired
from bezzbrainos.providers.model_adapter import OpenCodeAdapter, Response
from bezzbrainos.providers.streaming import run_live
from bezzbrainos.storage.migration import exclusive_runtime

class FakeAdapter:
    def __init__(self):self.calls=[]
    def __call__(self,model,prompt):
        self.calls.append((model,prompt));return Response('BEZZ_ANSWER_V1 Example response.',None)

class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.data=Path(self.tmp.name)/'data';self.adapter=FakeAdapter();self.core=Core(self.data,self.adapter);self.key=self.core.new('Example')
    def request(self,question,share=False,confirmed=False):
        return dict(op='ask',session=self.key,question=question,share_current=share,confirmed=confirmed)
    def consent(self):
        return dispatch(self.core,dict(op='consent',session=self.key,enabled=True,tier='sol',confirmed=True))
    def test_sessions_and_history(self):
        self.assertEqual(dispatch(self.core,{'op':'sessions'})['active'],self.key)
        result=dispatch(self.core,self.request('3*57?'))
        self.assertEqual(result['text'],'= 171');self.assertEqual(result['calls'],())
        history=dispatch(self.core,{'op':'history','session':self.key});self.assertEqual(history['turns'][0]['answer'],'= 171')
        self.assertEqual(self.adapter.calls,[])
    def test_cloud_off_and_consent(self):
        with self.assertRaises(Blocked):dispatch(self.core,self.request('Explain MVC.'))
        with self.assertRaises(ValueError):dispatch(self.core,dict(op='consent',session=self.key,enabled=True,tier='sol',confirmed=False))
        self.consent();self.assertEqual(dispatch(self.core,self.request('Explain MVC.'))['text'],'Example response.')
    def test_share_only_selected_text(self):
        self.consent();dispatch(self.core,self.request('Explain MVC.'))
        q='Explain this selected excerpt:\ndef add(a,b):\n    return a+b'
        with self.assertRaises(Blocked):dispatch(self.core,self.request(q,True,False))
        dispatch(self.core,self.request(q,True,True));prompt=self.adapter.calls[-1][1]
        self.assertNotIn('Explain MVC.',prompt);self.assertIn('def add(a,b)',prompt)
        self.assertEqual(self.core.memory.history(self.key)[-1]['cloud_context'],'none')
        with self.assertRaises(ContextBoundaryRequired):dispatch(self.core,self.request('Continue.'))
        r=dispatch(self.core,self.request('What is ACID?'));self.assertEqual(r['isolated_turns'],2);self.assertNotIn('def add(a,b)',self.adapter.calls[-1][1]);self.assertNotIn('Explain MVC.',self.adapter.calls[-1][1])
        dispatch(self.core,{'op':'public_boundary','session':self.key,'confirmed':True})
        dispatch(self.core,self.request('Explain ACID.'));self.assertNotIn('def add(a,b)',self.adapter.calls[-1][1])
    def test_private_and_global_policy(self):
        self.consent();self.core.memory.lock_private(self.key)
        with self.assertRaises(Blocked):dispatch(self.core,self.request('Example public code.',True,True))
        self.assertEqual(self.adapter.calls,[])
    def test_unknown_operations_and_injected_fields(self):
        for req in [{'op':'exec','session':self.key},dict(self.request('3*57?'),shell='bad'),dict(self.request('3*57?'),confirmed='yes')]:
            with self.assertRaises(ValueError):dispatch(self.core,req)
    def test_selection_rejects_secret_marker(self):
        self.consent()
        with self.assertRaises(Blocked):dispatch(self.core,self.request('password = example',True,True))
        self.assertEqual(self.adapter.calls,[])
    def test_new_and_budget_no_inference(self):
        s=dispatch(self.core,{'op':'new','title':'Example two'});self.assertFalse(s['cloud'])
        self.assertEqual(dispatch(self.core,{'op':'budget'})['calls_started'],0)
        dispatch(self.core,{'op':'resume','session':self.key});self.assertEqual(self.core.active(),self.key)
    def process(self,req,keep_open=False):
        proc=subprocess.Popen([sys.executable,'-B','-m','bezzbrainos.ide_bridge','--data',str(self.data)],cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf-8')
        if keep_open:
            try:
                proc.stdin.write(json.dumps(req)+'\n');proc.stdin.flush()
                proc.wait(timeout=20);out=proc.stdout.read();err=proc.stderr.read()
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                proc.stdin.close();proc.stdout.close();proc.stderr.close()
        else:out,err=proc.communicate(json.dumps(req)+'\n',timeout=20)
        return proc.returncode,[json.loads(l) for l in out.splitlines()],err
    def test_real_stdio_shares_database(self):
        code,events,err=self.process(self.request('3*57?'),True)
        self.assertEqual(code,0,err);self.assertEqual(events[-1]['data']['text'],'= 171')
        self.assertEqual(self.core.memory.history(self.key)[-1]['answer'],'= 171')
    def test_real_stdio_context_error_has_typed_recovery_code(self):
        self.consent();dispatch(self.core,self.request('Explain this excerpt:\nFictional code',True,True))
        code,events,_=self.process(self.request('Continue.'),True)
        self.assertNotEqual(code,0);self.assertEqual(events[-1]['code'],'context_boundary_required')
        self.assertEqual(len(self.core.memory.history(self.key)),1)
    def test_real_stdio_lock(self):
        with exclusive_runtime(self.data.parent):
            code,events,_=self.process({'op':'sessions'})
        self.assertNotEqual(code,0);self.assertIn('Another BezzBrainOS process',events[-1]['message'])
    def test_real_stdio_eof_cancels(self):
        # EOF is a cancellation signal, before any provider dispatch.
        code,events,_=self.process(self.request('Explain MVC.'))
        self.assertNotEqual(code,0);self.assertEqual(events[-1]['type'],'error');self.assertEqual(self.core.memory.history(self.key),[])
    def test_cancel_before_provider_launch(self):
        event=threading.Event();event.set()
        with patch('bezzbrainos.providers.streaming.LiveObserver') as observer:
            with self.assertRaises(KeyboardInterrupt):run_live(['fake'],self.data,lambda _:None,cancel_event=event)
            observer.assert_not_called()
        adapter=OpenCodeAdapter(self.data,cancel_event=event)
        with self.assertRaises(KeyboardInterrupt):adapter('openai/gpt-6-luna','BezzBrainOS prompt')
    def test_cancel_live_subprocess(self):
        event=threading.Event()
        timer=threading.Timer(.25,event.set)
        with patch('bezzbrainos.providers.streaming.LiveObserver'):
            timer.start()
            try:
                with self.assertRaises(KeyboardInterrupt):
                    run_live([sys.executable,'-c','import time; time.sleep(20)'],self.data,lambda _:None,cancel_event=event,timeout=10)
            finally:timer.cancel();timer.join()
    def test_cancelled_adapter_no_saved_turn(self):
        self.consent()
        class CancelAdapter(FakeAdapter):
            def check_cancelled(self):
                if self.calls:raise KeyboardInterrupt
        self.core.adapter=CancelAdapter()
        with self.assertRaises(KeyboardInterrupt):dispatch(self.core,self.request('Explain MVC.'))
        self.assertEqual(self.core.memory.history(self.key),[])

if __name__=='__main__':unittest.main()
