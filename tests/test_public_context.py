"""Mixed-consent conversations: inspect the actual outbound prompts, offline."""
import tempfile
import unittest
from pathlib import Path
from bezzbrainos.runtime.core import Core, Blocked, ContextBoundaryRequired, PYTHON
from bezzbrainos.providers.model_adapter import MODELS, Response

class FakeAdapter:
    def __init__(self):self.calls=[];self.answers=[]
    def __call__(self,model,prompt):
        self.calls.append((model,prompt))
        return Response(self.answers.pop(0) if self.answers else 'BEZZ_ANSWER_V1 Public answer.',None)

class PublicContextTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.data=Path(tmp.name)/'data';self.adapter=FakeAdapter();self.core=Core(self.data,self.adapter);self.key=self.core.new()
        self.core.consent(self.key,True,'sol',confirmed=True)
    def ask(self,q,**kw):return self.core.ask(self.key,q,**kw)
    def restricted(self):
        self.adapter.answers=['BEZZ_ANSWER_V1 RESTRICTED_RESPONSE_MARKER']
        self.ask('Explain this excerpt:\nRESTRICTED_SOURCE_MARKER',share_current=True,confirmed=True)
    def assert_clean(self,prompt):
        for marker in ('RESTRICTED_SOURCE_MARKER','RESTRICTED_RESPONSE_MARKER','OLDER_PUBLIC_MARKER'):
            self.assertNotIn(marker,prompt)
    def test_independent_question_and_followup_after_one_time_share(self):
        self.core.memory.append(self.key,'Old topic','OLDER_PUBLIC_MARKER','cloud',MODELS['luna'],1,cloud_context='bezz_public_cloud')
        self.restricted();self.adapter.answers=['BEZZ_ANSWER_V1 ACID_PUBLIC_MARKER','BEZZ_ANSWER_V1 Example.']
        r=self.ask('What is ACID?');self.assertEqual(r.isolated_turns,2);self.assertEqual(r.included_turns,0);self.assertEqual(r.calls,(MODELS['luna'],))
        self.assert_clean(self.adapter.calls[-1][1]);self.assertIn('What is ACID?',self.adapter.calls[-1][1])
        r=self.ask('Give an example.');self.assertEqual(r.isolated_turns,2);self.assertIn('ACID_PUBLIC_MARKER',self.adapter.calls[-1][1]);self.assert_clean(self.adapter.calls[-1][1]);self.assertEqual(len(self.core.memory.history(self.key)),4)
        self.assertEqual(self.core.session_policy(self.key)['public_after'],0)
    def test_ambiguous_request_immediately_after_restricted_turn_is_blocked(self):
        self.restricted();before=len(self.adapter.calls)
        for q in ['Continue.','Give an example.','Explain this.','Explain the function.','Summarize the previous answer.','Riassumi.','Spiegami la funzione.','Summarize the entire conversation.']:
            with self.subTest(q=q),self.assertRaises(ContextBoundaryRequired):self.ask(q)
        self.assertEqual(len(self.adapter.calls),before);self.assertEqual(len(self.core.memory.history(self.key)),1)
    def test_explicit_old_or_selected_context_reference_remains_blocked_after_new_topic(self):
        self.restricted();self.ask('What is ACID?');before=len(self.adapter.calls)
        for q in ['Summarize the entire conversation.','Explain the previous code.','Explain the selected excerpt.','Return to the original function.']:
            with self.subTest(q=q),self.assertRaises(Blocked):self.ask(q)
        self.assertEqual(len(self.adapter.calls),before)
    def test_no_private_payload_in_router_or_worker(self):
        self.restricted();self.adapter.answers=['BEZZ_ROUTE_V1 {"tier":"sol"}','BEZZ_ANSWER_V1 Example.']
        r=self.ask('Compare optimistic and pessimistic locking.');self.assertEqual(r.calls,(MODELS['luna'],MODELS['sol']))
        for _,p in self.adapter.calls[-2:]:self.assert_clean(p);self.assertTrue(p.startswith('BezzBrainOS '));self.assertIn('Some earlier exchanges are unavailable',p)
    def test_current_prompt_checks_never_bypassed(self):
        self.restricted();before=len(self.adapter.calls)
        for q in ['Explain my password.','Explain abc@example.test.','Explain private data.','Explain ACID.\nRESTRICTED_SOURCE_MARKER']:
            with self.subTest(q=q),self.assertRaises(Blocked) as e:self.ask(q)
            self.assertNotIsInstance(e.exception,ContextBoundaryRequired)
        self.assertEqual(len(self.adapter.calls),before)
    def test_privacy_and_budget_still_hard_stops(self):
        self.restricted();before=len(self.adapter.calls);self.core.set_budget(before,500000)
        with self.assertRaises(Blocked):self.ask('What is ACID?')
        self.core.set_budget(50,500000);self.core.consent(self.key,False)
        with self.assertRaises(Blocked):self.ask('What is ACID?')
        self.core.consent(self.key,True,'sol',confirmed=True);self.core.memory.lock_private(self.key)
        with self.assertRaises(Blocked):self.ask('What is ACID?')
        self.assertEqual(len(self.adapter.calls),before)
    def test_multiple_barriers_and_reopen(self):
        self.restricted();self.ask('What is ACID?');self.restricted()
        reopened=Core(self.data,self.adapter);r=reopened.ask(self.key,'Spiegami il controllo di gestione.')
        self.assertEqual(r.isolated_turns,3);self.assertNotIn('What is ACID?',self.adapter.calls[-1][1]);self.assert_clean(self.adapter.calls[-1][1]);self.assertEqual(len(reopened.memory.history(self.key)),4)
    def test_calculation_only_public_suffix_is_recomputed(self):
        self.restricted();self.ask('3*57?');r=self.ask('What is ACID?')
        self.assertEqual(r.isolated_turns,1);self.assertIn('= 171',self.adapter.calls[-1][1]);self.assert_clean(self.adapter.calls[-1][1])
    def test_explicit_boundary_does_not_authorize_restricted_history(self):
        self.restricted();self.core.public_boundary(self.key,confirmed=True);r=self.ask('What is ACID?')
        self.assertEqual(r.isolated_turns,0);self.assert_clean(self.adapter.calls[-1][1]);self.assertEqual(len(self.core.memory.history(self.key)),2)
