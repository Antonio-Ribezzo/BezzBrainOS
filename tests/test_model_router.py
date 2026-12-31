import json, tempfile, unittest, subprocess
from pathlib import Path
from unittest.mock import patch
from bezzbrainos.runtime.core import Core, Blocked, route_decision, make_prompt
from bezzbrainos.runtime.model_registry import MODELS, REGISTRY, weighted_today
from bezzbrainos.providers.model_adapter import OpenCodeAdapter, ModelFailure, Response
from tests.test_bezz_core import FakeAdapter, USAGE
from bezzbrainos.providers.streaming import preview_answer
from bezzbrainos.providers.luna_transport import verify_export, CloudProtocolError


def frame(tier='sol',reason='complex_reasoning',effort='medium'):
    return 'BEZZ_ROUTE_V2 '+json.dumps(dict(tier=tier,reason=reason,effort=effort))

class RouterTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.data=Path(tmp.name)/'data';self.adapter=FakeAdapter();self.core=Core(self.data,self.adapter)
        self.key=self.core.new();self.core.consent(self.key,True,'sol',confirmed=True)
    def test_registry(self):
        self.assertEqual(list(MODELS),['luna','terra','sol','astra'])
        self.assertEqual([m.weight for m in REGISTRY.values()],[1,10,20,80])
    def test_same_session_upgrade_and_return(self):
        self.adapter.answers=[frame(),'Architecture with quorum.','Summary: quorum.']
        r=self.core.ask(self.key,'Design a distributed architecture.')
        self.assertEqual(r.calls,(MODELS['luna'],MODELS['sol']))
        self.assertEqual(r.route_reason,'complex_reasoning');self.assertEqual(r.efforts,('default','default'))
        r=self.core.ask(self.key,'Summarize the architecture.')
        self.assertEqual(r.calls,(MODELS['luna'],));self.assertEqual(r.route_reason,'direct_answer')
        self.assertIn('Architecture with quorum.',self.adapter.calls[-1][1])
        self.assertEqual(self.core.budget()['weighted_units'],2640)
    def test_tier_gate(self):
        self.adapter.answers=[frame('astra',effort='high')]
        with self.assertRaises(Blocked):self.core.ask(self.key,'Analyze strategic risks.')
        self.assertEqual(len(self.adapter.calls),1)
    def test_second_escalation_refused(self):
        self.adapter.answers=[frame(),frame('astra',effort='high')]
        with self.assertRaises(Blocked):self.core.ask(self.key,'Analyze strategic risks.')
        self.assertEqual(len(self.adapter.calls),2)
    def test_weighted_budget_persistent_and_before_second(self):
        self.core.set_weighted_budget(120);self.adapter.answers=[frame()]
        with self.assertRaises(Blocked):self.core.ask(self.key,'Analyze strategic risks.')
        self.assertEqual(len(self.adapter.calls),1)
        self.assertFalse(self.core.budget()['allowed'])
        reopened=Core(self.data,self.adapter);self.assertEqual(reopened.budget()['weighted_limit'],120)
        self.assertEqual(reopened.ask(self.key,'3*57?').text,'= 171')
        reopened.set_weighted_budget(0);self.assertTrue(reopened.budget()['allowed'])
    def test_unknown_charge_weighted(self):
        self.adapter.answers=[frame(),ModelFailure()]
        with self.assertRaises(ModelFailure):self.core.ask(self.key,'Analyze strategic risks.')
        self.assertEqual(self.core.budget()['weighted_units'],240120)
        self.assertEqual(self.core.budget()['weighted_unknown_runs'],1)
    def test_unknown_historical_model(self):
        self.core.ledger.begin('old','cloud','openai/older','old');self.core.ledger.finish('old','completed',1,USAGE)
        self.assertEqual(weighted_today(self.core.memory),{'units':9600,'unknown_runs':0,'unmapped_runs':1})
    def test_adaptive_effort_routing(self):
        class Adaptive(FakeAdapter):
            def choose_effort(self,model,effort):return effort
            def __call__(self,model,prompt,*,effort='default'):
                self.efforts=getattr(self,'efforts',[])+[effort]
                return super().__call__(model,prompt)
        adapter=Adaptive();adapter.answers=[frame('sol',effort='high'),'Answer.'];self.core.adapter=adapter
        r=self.core.ask(self.key,'Analyze strategic risks.')
        self.assertEqual(adapter.efforts,['low','high']);self.assertEqual(r.efforts,('low','high'))
    def test_invalid_route_fields(self):
        for raw in [frame('luna'),frame('terra',effort='high'),frame(reason='arbitrary instruction'),frame(effort='max'), 'BEZZ_ROUTE_V2 {"tier":"sol","tier":"terra","reason":"quality_risk","effort":"low"}',frame()+'\nextra',frame()[:-1]+',"task":"new"}']:
            with self.subTest(raw=raw),self.assertRaises(ValueError):route_decision(raw)
    def test_prompt_weights_and_control(self):
        prompt,_=make_prompt('Explain MVC.',[],['terra','sol'])
        self.assertIn('weight 10',prompt);self.assertIn('weight 20',prompt);self.assertNotIn('weight 80',prompt)
        self.assertIsNone(preview_answer('BEZZ_ANSWER_V1 '+frame()))
        self.assertEqual(route_decision('BEZZ_ROUTE_V1 {"tier":"terra"}'),('terra','legacy_escalation','low'))

class VariantTests(unittest.TestCase):
    def test_effort_opt_in(self):
        root=Path(__file__).resolve().parents[1]/'cloud-workspace'
        self.assertEqual(OpenCodeAdapter(root).choose_effort(MODELS['luna'],'low'),'default')
        a=OpenCodeAdapter(root,adaptive_effort=True)
        self.assertEqual(a.choose_effort(MODELS['luna'],'low'),'low')
        self.assertEqual(a.choose_effort(MODELS['luna'],'high'),'default')
        with patch('bezzbrainos.providers.model_adapter.subprocess.run') as run:
            with self.assertRaises(ValueError):a(MODELS['luna'],'BezzBrainOS example',effort='high')
            run.assert_not_called()
    def test_variant_export_and_native_selector(self):
        root=Path(__file__).resolve().parents[1]/'cloud-workspace';adapter=OpenCodeAdapter(root,adaptive_effort=True)
        prompt='BezzBrainOS example';model=MODELS['sol'];session='ses_demo';raw='Answer.'
        events=[{'type':'step_start','sessionID':session,'timestamp':1,'part':{'id':'p1','messageID':'m'}},{'type':'text','sessionID':session,'timestamp':2,'part':{'id':'p2','messageID':'m','text':raw}},{'type':'step_finish','sessionID':session,'timestamp':3,'part':{'id':'p3','messageID':'m','reason':'stop','tokens':{'input':100,'output':20,'reasoning':0,'cache':{'read':0,'write':0}},'cost':0}}]
        info={'providerID':'openai','id':model.split('/')[1],'variant':'medium'};export={'info':{'id':session,'agent':'direct-answer','outcome':'succeeded','model':info.copy()},'messages':[{'type':'user','text':prompt,'files':[]},{'type':'assistant','agent':'direct-answer','finish':'stop','model':info.copy(),'content':[{'type':'text','text':raw}]}]}
        def results():return [subprocess.CompletedProcess([],0,'\n'.join(map(json.dumps,events))),subprocess.CompletedProcess([],0,json.dumps(export))]
        with patch('bezzbrainos.providers.model_adapter.find_executable',return_value=Path('opencode.exe')),patch('bezzbrainos.providers.model_adapter.subprocess.run',side_effect=results()) as run:
            self.assertEqual(adapter(model,prompt,effort='medium').text,raw)
            self.assertIn(model+'#medium',run.call_args_list[0].args[0]);self.assertEqual(run.call_count,2)
        export['messages'][1]['model']['variant']='high'
        with self.assertRaises(CloudProtocolError):verify_export(json.dumps(export),prompt,session,raw,expected_model=model,expected_variant='medium')
        with patch('bezzbrainos.providers.model_adapter.find_executable',return_value=Path('opencode.exe')),patch('bezzbrainos.providers.model_adapter.subprocess.run',side_effect=results()) as run:
            with self.assertRaises(ModelFailure):adapter(model,prompt,effort='medium')
            self.assertEqual(run.call_count,2)
