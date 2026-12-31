"""Local library protocol and one-shot reviews, with synthetic records only."""
from pathlib import Path
import tempfile
import unittest
from bezzbrainos.ide_bridge import dispatch
from bezzbrainos.runtime.core import Core, Blocked
from bezzbrainos.providers.model_adapter import Response


class Fake:
    def __init__(self): self.calls=[]
    def __call__(self,model,prompt):
        self.calls.append((model,prompt))
        return Response('BEZZ_ANSWER_V1 Example [M1] [K1].',None)


class LibraryBridgeTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name);self.fake=Fake();self.core=Core(self.root/'data',self.fake)
        self.key=self.core.new('Demo')
    def call(self,op,**kw): return dispatch(self.core,dict(op=op,**kw))
    def add(self,content='Prefer accounting exercises.'):
        return self.call('memory_add',domain='study',category='preferences',content=content,confirmed=True)
    def consent(self): self.call('consent',session=self.key,enabled=True,tier='sol',confirmed=True)
    def memory_row(self): return self.call('memory_catalog')['rows'][0]
    def doc(self):
        p=self.root/'demo.md';p.write_text('# Accounting\n\nFixed costs stay stable.\n',encoding='utf-8')
        key=self.call('document_import',path=str(p),confirmed=True)['id'];return key,p
    def doc_row(self): return self.call('document_catalog')['rows'][0]
    def test_memory_catalog_mutation_confirmation_and_stale(self):
        self.add();row=self.memory_row();base=dict(id=row['id'],snapshot=row['snapshot'])
        self.assertEqual(row['visibility'],'restricted')
        with self.assertRaises(ValueError):self.call('memory_delete',**base,confirmed=False)
        self.call('memory_edit',**base,domain='study',category='goals',content='Complete accounting course.',confirmed=True)
        with self.assertRaises(ValueError):self.call('memory_delete',**base,confirmed=True)
        latest=self.memory_row();self.call('memory_delete',id=latest['id'],snapshot=latest['snapshot'],confirmed=True)
        self.assertEqual(self.call('memory_catalog')['rows'],[]);self.assertEqual(self.fake.calls,[])
    def test_memory_approved_snapshot_and_isolation(self):
        self.add();self.core.personal.add('ideas','Unrelated inventory application.',domain='business');self.consent()
        fields=dict(session=self.key,question='Explain my accounting study preferences.',domain='study')
        review=self.call('memory_prepare',**fields);self.assertIn('accounting exercises',review['payload']);self.assertNotIn('inventory',review['payload'])
        with self.assertRaises(ValueError):self.call('memory_send',**fields,snapshot=review['snapshot'],confirmed=False)
        self.assertEqual(self.fake.calls,[])
        self.call('memory_send',**fields,snapshot=review['snapshot'],confirmed=True)
        self.assertEqual(len(self.fake.calls),1);self.assertIn('accounting exercises',self.fake.calls[-1][1]);self.assertNotIn('inventory',self.fake.calls[-1][1]);self.assertEqual(self.core.memory.history(self.key)[-1]['cloud_context'],'none')
        self.call('ask',session=self.key,question='What is ACID?',share_current=False,confirmed=False)
        self.assertNotIn('accounting exercises',self.fake.calls[-1][1])
    def test_memory_stale_and_wrong_session(self):
        self.add();self.consent();fields=dict(session=self.key,question='accounting',domain='study');review=self.call('memory_prepare',**fields)
        other=self.core.new('Other');self.core.consent(other,True,'luna',confirmed=True)
        with self.assertRaises(ValueError):self.call('memory_send',**{**fields,'session':other},snapshot=review['snapshot'],confirmed=True)
        row=self.memory_row();self.call('memory_edit',id=row['id'],snapshot=row['snapshot'],domain='study',category='preferences',content='Prefer accounting tutorials.',confirmed=True)
        with self.assertRaises(ValueError):self.call('memory_send',**fields,snapshot=review['snapshot'],confirmed=True)
        self.assertEqual(self.fake.calls,[])
    def test_document_catalog_search_refresh_delete(self):
        key,p=self.doc();row=self.doc_row();self.assertNotIn('content',row);self.assertEqual(row['visibility'],'restricted')
        result=self.call('document_search',query='fixed costs',document_id=key,category=None);self.assertIn('Fixed costs',result['rows'][0]['content'])
        self.call('document_meta',id=key,snapshot=row['snapshot'],category='study/accounting',visibility='personal',confirmed=True)
        row=self.doc_row();p.write_text('Variable costs change.',encoding='utf-8')
        self.call('document_refresh',id=key,snapshot=row['snapshot'],path=str(p),confirmed=True)
        row=self.doc_row();self.assertEqual(row['visibility'],'restricted');self.assertEqual(row['id'],key)
        self.call('document_delete',id=key,snapshot=row['snapshot'],confirmed=True);self.assertTrue(p.exists());self.assertEqual(self.call('document_catalog')['rows'],[])
        self.assertEqual(self.fake.calls,[])
    def test_document_review_policy_and_stale(self):
        key,p=self.doc();fields=dict(session=self.key,question='Explain fixed costs.',document_id=key,category=None)
        with self.assertRaises(Blocked):self.call('knowledge_prepare',**fields)
        self.consent()
        with self.assertRaises(ValueError):self.call('knowledge_prepare',**fields)
        row=self.doc_row();self.call('document_meta',id=key,snapshot=row['snapshot'],category='study/accounting',visibility='personal',confirmed=True)
        review=self.call('knowledge_prepare',**fields)
        with self.assertRaises(ValueError):self.call('knowledge_send',**fields,snapshot='invalid',confirmed=True)
        self.call('knowledge_send',**fields,snapshot=review['snapshot'],confirmed=True)
        self.assertEqual(len(self.fake.calls),1);self.assertIn('Fixed costs stay stable',self.fake.calls[0][1]);self.assertEqual(self.core.memory.history(self.key)[-1]['cloud_context'],'none')
        row=self.doc_row();self.call('document_meta',id=key,snapshot=row['snapshot'],category='study/accounting',visibility='restricted',confirmed=True)
        with self.assertRaises((ValueError,Blocked)):self.call('knowledge_send',**fields,snapshot=review['snapshot'],confirmed=True)
        self.assertEqual(len(self.fake.calls),1)
    def test_discovery_intercepts_without_cloud(self):
        self.consent();r=self.call('ask',session=self.key,question='I prefer learning through practical examples.',share_current=False,confirmed=False)
        self.assertEqual(len(r['discovery']['candidates']),1);self.assertEqual(self.core.personal.catalog(),[])
        candidate=r['discovery']['candidates'][0];self.call('discovery_save',session=self.key,**candidate,confirmed=True)
        again=self.call('ask',session=self.key,question=candidate['content'],share_current=False,confirmed=False)
        self.assertEqual(again['discovery']['candidates'],[])
        self.core.memory.lock_private(self.key)
        with self.assertRaises(ValueError):self.call('discovery_save',session=self.key,domain='study',category='goals',content='I plan to study accounting.',confirmed=True)
        self.assertEqual(self.fake.calls,[]);self.assertEqual(self.core.memory.history(self.key),[])
    def test_strict_bridge_fields(self):
        with self.assertRaises(ValueError):self.call('memory_catalog',extra=True)
        with self.assertRaises(ValueError):self.call('document_import',path='demo.md',confirmed='yes')
        with self.assertRaises(ValueError):self.call('memory_add',domain='fake',category='preferences',content='Demo.',confirmed=True)
        self.assertEqual(self.fake.calls,[])
