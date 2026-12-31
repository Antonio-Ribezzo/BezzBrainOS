from pathlib import Path
import tempfile, unittest, json, sqlite3, shutil, subprocess
from unittest.mock import patch
from bezzbrainos.runtime.core import Core, Blocked, ContextBoundaryRequired, make_prompt, route_request, PYTHON
from bezzbrainos.providers.model_adapter import MODELS, Response, ModelFailure, OpenCodeAdapter
from bezzbrainos.storage.migration import copy_legacy, exclusive_runtime
from bezzbrainos.storage.memory import Memory
from bezzbrainos.storage.personal_memory import PersonalMemory
from bezzbrainos.storage.knowledge import Knowledge
from bezzbrainos.storage.usage_ledger import UsageLedger
from bezzbrainos.cli import clean, main

USAGE={'status':'observed','started_steps':1,'finished_steps':1,'tokens':{'input':100,'output':20,'reasoning':0,'cache_read':0,'cache_write':0}}

class FakeAdapter:
    def __init__(self):self.calls=[];self.answers=[]
    def __call__(self,model,prompt):
        self.calls.append((model,prompt))
        answer=self.answers.pop(0) if self.answers else 'Answer.'
        if isinstance(answer,BaseException):raise answer
        return Response(answer,USAGE)

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.data=Path(self.tmp.name)/'data';self.adapter=FakeAdapter();self.core=Core(self.data,self.adapter);self.key=self.core.new('Daily life')
    def authorize(self,tier='sol'):self.core.consent(self.key,True,tier,confirmed=True)
    def ask(self,q,**kwargs):return self.core.ask(self.key,q,**kwargs)
    def models(self):return [m for m,_ in self.adapter.calls]
    def test_default_no_cloud_and_math_works(self):
        self.assertEqual(self.ask('3*57?').text,'= 171')
        with self.assertRaises(Blocked):self.ask('Explain MVC.')
        self.assertEqual(self.models(),[])
    def test_consent_explicit(self):
        with self.assertRaises(Blocked):self.core.consent(self.key,True,'sol')
        self.authorize();self.core.consent(self.key,False)
        with self.assertRaises(Blocked):self.ask('Explain MVC.')
    def test_same_chat_dynamic_upgrade_and_deescalation(self):
        self.authorize();self.adapter.answers=['MVC separates responsibilities.','BEZZ_ROUTE_V1 {"tier":"sol"}','Architecture with event-driven services.','Summary: event-driven services.']
        self.assertEqual(self.ask('3*57?').model,PYTHON)
        self.assertEqual(self.ask('Explain MVC.').model,MODELS['luna'])
        r=self.ask('Design a distributed architecture with consistency trade-offs.')
        self.assertEqual(r.model,MODELS['sol']);self.assertEqual(r.calls,(MODELS['luna'],MODELS['sol']))
        self.assertEqual(self.ask('171*2?').text,'= 342')
        self.assertEqual(self.ask('Summarize the architecture.').model,MODELS['luna'])
        self.assertEqual(self.models(),[MODELS['luna'],MODELS['luna'],MODELS['sol'],MODELS['luna']])
        self.assertIn('Architecture with event-driven services.',self.adapter.calls[-1][1]);self.assertIn('= 342',self.adapter.calls[-1][1]);self.assertEqual(len(self.core.memory.history(self.key)),5)
    def test_terra_authorized_and_astra_denied(self):
        self.authorize('terra');self.adapter.answers=['BEZZ_ROUTE_V1 {"tier":"terra"}','Intermediate answer.','BEZZ_ROUTE_V1 {"tier":"astra"}']
        self.assertEqual(self.ask('Compare two market segmentation approaches.').model,MODELS['terra'])
        with self.assertRaises(Blocked):self.ask('Analyze strategic risks.')
        self.assertEqual(self.models(),[MODELS['luna'],MODELS['terra'],MODELS['luna']])
        self.assertEqual(len(self.core.memory.history(self.key)),1)
    def test_astra_explicit_ceiling(self):
        self.authorize('astra');self.adapter.answers=['BEZZ_ROUTE_V1 {"tier":"astra"}','Advanced response.']
        self.assertEqual(self.ask('Analyze an exceptionally difficult mathematical proof.').model,MODELS['astra'])
    def test_worker_cannot_chain(self):
        self.authorize('astra');self.adapter.answers=['BEZZ_ROUTE_V1 {"tier":"sol"}','BEZZ_ROUTE_V1 {"tier":"astra"}']
        with self.assertRaises(Blocked):self.ask('Analyze strategic risks.')
        self.assertEqual(len(self.models()),2);self.assertEqual(self.core.memory.history(self.key),[])
    def test_math_semantic_one_call(self):
        self.authorize();self.adapter.answers=['PAIOS_TOOL_V1 {"tool":"calculator","args":{"expression":"57*3","unit":"EUR"},"language":"it"}']
        self.assertIn('171 EUR',self.ask('Ho 57 prodotti da 3 euro ciascuno, quanto incasso?').text)
        self.assertEqual(self.models(),[MODELS['luna']]);self.assertEqual(self.core.budget()['calls_started'],1)
    def test_no_memory_tool_from_model(self):
        self.authorize();self.adapter.answers=['PAIOS_TOOL_V1 {"tool":"memory_list","args":{"category":"goals"},"language":"en"}']
        with self.assertRaises(ValueError):self.ask('Explain MVC.')
        self.assertEqual(self.core.memory.history(self.key),[])
    def test_personal_data_local_and_no_provider(self):
        self.authorize();self.core.personal.add('goals','Fictional private plan','restricted')
        self.assertIn('Fictional private plan',self.ask('List my saved goals').text)
        # Local memory retrieval may permanently lock the session; isolation must not unlock it.
        with self.assertRaises(Blocked):self.ask('Explain MVC.')
        self.assertEqual(self.models(),[])
    def test_public_boundary_retains_history_but_excludes_prior_legacy_turns(self):
        self.core.memory.append(self.key,'Old private prompt','OLD_PRIVATE_MARKER','local',PYTHON,0)
        self.authorize()
        with self.assertRaises(ContextBoundaryRequired):self.ask('Continue.')
        self.core.public_boundary(self.key,confirmed=True);self.ask('Explain MVC.')
        self.assertNotIn('OLD_PRIVATE_MARKER',self.adapter.calls[0][1]);self.assertEqual(len(self.core.memory.history(self.key)),2)
    def test_old_cloud_turns_not_automatically_reauthorized(self):
        self.core.memory.append(self.key,'Explain MVC.','LEGACY_CONTEXT_MARKER','cloud',MODELS['luna'],1)
        self.authorize()
        with self.assertRaises(Blocked):self.ask('Give an example.')
        self.assertEqual(self.models(),[])
    def test_private_session_is_hard_stop(self):
        self.authorize();self.core.memory.lock_private(self.key)
        with self.assertRaises(Blocked):self.ask('Explain MVC.')
        with self.assertRaises(Blocked):self.core.public_boundary(self.key,confirmed=True)
        with self.assertRaises(Blocked):self.ask('Explain MVC.',share_current=True,confirmed=True)
        self.assertEqual(self.models(),[])
    def test_current_private_prompt_after_public_history(self):
        self.authorize();self.ask('Explain MVC.')
        for q in ['My password is fake','Explain my saved document','I want to start a business.','See C:\\Users\\demo\\secret.txt','abc@example.test']:
            with self.assertRaises(Blocked):self.ask(q)
        self.assertEqual(len(self.models()),1)
    def test_share_only_current_text_and_no_automatic_reuse(self):
        self.authorize();self.ask('Explain MVC.');self.adapter.answers=['Study suggestion.']
        with self.assertRaises(Blocked):self.ask('Plan my study.',share_current=True)
        self.ask('Plan my study.',share_current=True,confirmed=True)
        self.assertNotIn('Explain MVC.',self.adapter.calls[-1][1]);self.assertIn('Plan my study.',self.adapter.calls[-1][1])
        with self.assertRaises(Blocked):self.ask('Continue.')
        with self.assertRaises(Blocked):self.ask('sk-abcdefghijklmnop',share_current=True,confirmed=True)
        self.assertEqual(len(self.models()),2)
    def test_budget_checked_before_second_call(self):
        self.authorize();self.core.set_budget(1,50000);self.adapter.answers=['BEZZ_ROUTE_V1 {"tier":"sol"}']
        with self.assertRaises(Blocked):self.ask('Analyze strategic risks.')
        self.assertEqual(self.models(),[MODELS['luna']]);self.assertEqual(self.core.budget()['budget_tokens'],120)
    def test_unknown_usage_conservatively_charged_and_no_retry(self):
        self.authorize();self.adapter.answers=[ModelFailure()]
        with self.assertRaises(ModelFailure):self.ask('Explain MVC.')
        self.assertEqual(len(self.models()),1);self.assertEqual(self.core.budget()['unknown_runs'],1);self.assertEqual(self.core.budget()['budget_tokens'],12000)
    def test_reopen_persistent_session_and_policy(self):
        self.authorize();self.ask('Explain MVC.')
        reopened=Core(self.data,self.adapter);self.assertEqual(reopened.active(),self.key);self.assertEqual(reopened.session_policy(self.key)['tier'],'sol')
        reopened.ask(self.key,'Give an example.');self.assertIn('Explain MVC.',self.adapter.calls[-1][1]);self.assertEqual(reopened.budget()['calls_started'],2)
    def test_global_local_only(self):
        self.authorize();p=self.core.policy.get();p['mode']='local_only';self.core.policy.save(p)
        with self.assertRaises(Blocked):self.ask('Explain MVC.')
        self.assertEqual(self.ask('3*57?').text,'= 171');self.assertEqual(self.models(),[])
    def test_context_limit_and_escaping(self):
        history=[{'question':'Q '+str(i),'answer':'a'*3000} for i in range(10)]
        prompt,omitted=make_prompt('Explain this.\nSecond line.',history,['sol'])
        self.assertNotIn('\n',prompt);self.assertLessEqual(len(prompt),12000);self.assertGreater(omitted,0);self.assertIn('Q 9',prompt)
    def test_route_parser_rejects_unknown_extra_duplicate(self):
        for text in ['BEZZ_ROUTE_V1 {"tier":"openai/gpt-unknown"}','BEZZ_ROUTE_V1 {"tier":"sol","tier":"astra"}','BEZZ_ROUTE_V1 {"tier":"sol","task":"x"}','BEZZ_ROUTE_V1 {"tier":"sol"}\nextra']:
            with self.assertRaises(ValueError):route_request(text)
    def test_terminal_sanitizes_escape_and_bidi(self):
        self.assertNotIn('\x1b',clean('\x1b[2Jx'));self.assertNotIn('\u202e',clean('x\u202e'))

class MigrationTests(unittest.TestCase):
    def test_sqlite_copy_preserves_conversations_memory_knowledge_and_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);src=root/'legacy';dst=root/'new';m=Memory(src/'conversations.sqlite3');key=m.create('Imported',private=True)
            m.append(key,'q','a','local',PYTHON,0);PersonalMemory(m).add('goals','Fictional goal');k=Knowledge(src/'knowledge.sqlite3');k.add('Fictional document','Cedar project budget.')
            with m.connect() as db:db.execute('CREATE TABLE legacy_extra (x TEXT)');db.execute("INSERT INTO legacy_extra VALUES('recovery metadata')")
            self.assertEqual(set(copy_legacy(src,dst)),{'conversations.sqlite3','knowledge.sqlite3'})
            copied=Memory(dst/'conversations.sqlite3');self.assertEqual(copied.history(key)[0]['answer'],'a');self.assertTrue(copied.get(key)['private']);self.assertEqual(PersonalMemory(copied).list()[0]['content'],'Fictional goal');self.assertTrue(Knowledge(dst/'knowledge.sqlite3').search('Cedar'))
            with copied.connect() as db:self.assertEqual(db.execute('SELECT x FROM legacy_extra').fetchone()[0],'recovery metadata')
            copied.create('New only');self.assertEqual(len(m.list()),1)
            with self.assertRaises(ValueError):copy_legacy(src,dst)
    def test_missing_source_and_invalid_db_leave_destination_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);src=root/'legacy';src.mkdir();dst=root/'new'
            with self.assertRaises(ValueError):copy_legacy(src,dst)
            (src/'conversations.sqlite3').write_text('not a database')
            with self.assertRaises(sqlite3.DatabaseError):copy_legacy(src,dst)
            self.assertFalse(dst.exists())
    def test_exclusive_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with exclusive_runtime(root):
                with self.assertRaises(ValueError):
                    with exclusive_runtime(root):pass
            with exclusive_runtime(root):pass

class TransportTests(unittest.TestCase):
    def test_native_command_and_verified_model_export(self):
        root=Path(__file__).resolve().parents[1]/'cloud-workspace';adapter=OpenCodeAdapter(root)
        prompt='BezzBrainOS example';model=MODELS['sol'];session='ses_demo';raw='Answer.'
        events=[{'type':'step_start','sessionID':session,'timestamp':1,'part':{'id':'p1','messageID':'m'}},{'type':'text','sessionID':session,'timestamp':2,'part':{'id':'p2','messageID':'m','text':raw}},{'type':'step_finish','sessionID':session,'timestamp':3,'part':{'id':'p3','messageID':'m','reason':'stop','tokens':{'input':100,'output':20,'reasoning':0,'cache':{'read':0,'write':0}},'cost':0}}]
        info={'providerID':'openai','id':model.split('/')[1]};export={'info':{'id':session,'agent':'direct-answer','outcome':'succeeded','model':info},'messages':[{'type':'user','text':prompt,'files':[]},{'type':'assistant','agent':'direct-answer','finish':'stop','model':info,'content':[{'type':'text','text':raw}]}]}
        with patch('bezzbrainos.providers.model_adapter.find_executable',return_value=Path('opencode.exe')),patch('bezzbrainos.providers.model_adapter.subprocess.run',side_effect=[subprocess.CompletedProcess([],0,'\n'.join(map(json.dumps,events))),subprocess.CompletedProcess([],0,json.dumps(export))]) as run:
            r=adapter(model,prompt);self.assertEqual(r.text,raw);self.assertEqual(r.usage['tokens']['input'],100);self.assertEqual(run.call_args_list[0].args[0][-1],prompt);self.assertFalse(run.call_args_list[0].kwargs['shell']);self.assertEqual(run.call_count,2)
        export['messages'][0]['text']='truncated'
        with patch('bezzbrainos.providers.model_adapter.find_executable',return_value=Path('opencode.exe')),patch('bezzbrainos.providers.model_adapter.subprocess.run',side_effect=[subprocess.CompletedProcess([],0,'\n'.join(map(json.dumps,events))),subprocess.CompletedProcess([],0,json.dumps(export))]):
            with self.assertRaises(ModelFailure):adapter(model,prompt)
    def test_modified_workspace_refused_before_execution(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'cloud';shutil.copytree(Path(__file__).resolve().parents[1]/'cloud-workspace',path)
            (path/'opencode.json').write_text('{}')
            with patch('bezzbrainos.providers.model_adapter.subprocess.run') as run:
                with self.assertRaises(ValueError):OpenCodeAdapter(path)(MODELS['luna'],'BezzBrainOS example')
                run.assert_not_called()
