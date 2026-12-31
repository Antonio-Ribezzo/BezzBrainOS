import contextlib
from dataclasses import replace
from contextlib import closing
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from bezzbrainos.cli import command
from bezzbrainos.runtime.core import Core, Blocked
from bezzbrainos.providers.model_adapter import MODELS
from bezzbrainos.storage.document_import import extract, local_path, MAX_FILE_BYTES, MAX_XML_BYTES
from bezzbrainos.storage.knowledge import Knowledge, MAX_REFERENCE_CHARS
from bezzbrainos.storage.memory_retrieval import rank
from tests.test_bezz_core import FakeAdapter


class KnowledgeEvolutionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.adapter=FakeAdapter();self.core=Core(self.root/'data',self.adapter)
        self.key=self.core.new('Synthetic knowledge review')
        self.path=self.root/'sample course.md'
        self.path.write_text('# Cost accounting\nFixed costs stay stable.\n\n# Variable costs\nFlour changes with output.\n',encoding='utf-8')

    def cli(self,line,approve=True):
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf), patch('bezzbrainos.cli.confirm',return_value=approve):
            self.assertEqual(command(self.core,self.key,line),(self.key,True))
        return buf.getvalue()

    def authorize(self):
        self.core.consent(self.key,True,'sol',confirmed=True)

    def shareable(self):
        key=self.core.import_document(self.path)
        self.core.document_metadata(key,'study/accounting','personal')
        return key

    def test_import_default_restricted_and_paths(self):
        self.assertIn('Import cancelled',self.cli(f'/document-import "{self.path}"',False))
        self.assertEqual(self.core.knowledge.list(),[])
        self.assertEqual(local_path(f'"{self.path}"'),self.path)
        self.assertIn('Imported locally:',self.cli(f'/document-import "{self.path}"'))
        doc=self.core.knowledge.list()[0]
        self.assertEqual(doc['visibility'],'restricted')
        self.assertEqual(doc['source_name'],self.path.name)
        self.assertNotIn(str(self.root),json.dumps(doc))
        self.assertEqual(doc['chunks'],2)
        hits=self.core.knowledge.search('Flour',doc['id'])
        self.assertEqual(hits[0]['location'],'Lines 4–5 | Variable costs')
        self.assertEqual(self.adapter.calls,[])

    def test_metadata_listing_and_local_search(self):
        key=self.core.import_document(self.path)
        self.assertIn('Metadata change cancelled',self.cli(f'/document-meta {key} personal study/accounting',False))
        self.assertEqual(self.core.knowledge.get(key)['visibility'],'restricted')
        self.cli(f'/document-meta {key} personal study/accounting')
        self.assertIn(key,self.cli('/documents study/accounting'))
        self.assertIn('Local documents: 0',self.cli('/documents unrelated'))
        self.assertIn('"characters"',self.cli(f'/document-show {key}'))
        self.assertIn('Flour changes',self.cli(f'/search --document {key} Flour'))
        self.assertIn('Local excerpts: 0',self.cli(f'/search --document {key} spectroscopy'))
        self.assertIn('Flour changes',self.cli('/search --category study/accounting Flour'))
        self.assertIn('Local excerpts: 0',self.cli('/search --category unrelated Flour'))
        self.assertEqual(self.adapter.calls,[])

    def test_txt_locations_and_fenced_markdown(self):
        txt=self.root/'utf8.txt';txt.write_text('contabilità\n'*51,encoding='utf-8-sig')
        doc=extract(txt)
        self.assertEqual([x[0] for x in doc.sections],['Lines 1–50','Lines 51–51'])
        self.assertIn('contabilità',doc.sections[0][1])
        self.path.write_text('# Actual\n```py\n# Not a heading\n```\n',encoding='utf-8')
        self.assertEqual(len(extract(self.path).sections),1)

    def test_docx_body_paragraph_table_and_xml_rejection(self):
        p=self.root/'sample.docx'
        ns='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
        xml=f'''<w:document xmlns:w="{ns}"><w:body>
        <w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Costs</w:t></w:r></w:p>
        <w:p><w:r><w:t>Rent is fixed.</w:t></w:r></w:p>
        <w:tbl><w:tr><w:tc><w:p><w:r><w:t>Rent</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>100</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
        </w:body></w:document>'''
        with zipfile.ZipFile(p,'w') as z:z.writestr('word/document.xml',xml)
        doc=extract(p)
        self.assertIn(('Paragraph 2 | Costs','Rent is fixed.'),doc.sections)
        self.assertIn(('Table 1, row 1','Rent | 100'),doc.sections)
        self.assertIn('rendered page numbers',doc.warnings)
        with zipfile.ZipFile(p,'w') as z:z.writestr('word/document.xml','<!DOCTYPE x [<!ENTITY x "bad">]>'+xml)
        with self.assertRaises(ValueError):extract(p)
        with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED) as z:z.writestr('word/document.xml',b'x'*(MAX_XML_BYTES+1))
        with self.assertRaises(ValueError):extract(p)

    def test_invalid_inputs_and_limits_leave_library_unchanged(self):
        bad=self.root/'bad.txt'
        for content in [b'',b'\xff',b'abc\x00def',b'x'*2000001]:
            bad.write_bytes(content)
            with self.assertRaises(ValueError):self.core.import_document(bad)
        with bad.open('wb') as f:f.truncate(MAX_FILE_BYTES+1)
        with self.assertRaises(ValueError):extract(bad)
        with self.assertRaises(ValueError):extract(self.root/'missing.txt')
        with self.assertRaises(ValueError):extract(self.root/'unsupported.exe')
        self.assertEqual(self.core.knowledge.list(),[])

    def test_pdf_text_pages_and_encrypted(self):
        try:
            from pypdf import PdfWriter
            from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
        except ImportError:self.skipTest('optional pypdf not installed')
        writer=PdfWriter()
        for text in ['Fixed costs','Variable costs']:
            page=writer.add_blank_page(300,300)
            font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
            page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):font})})
            stream=DecodedStreamObject();stream.set_data(f'BT /F1 12 Tf 10 100 Td ({text}) Tj ET'.encode())
            page[NameObject('/Contents')]=writer._add_object(stream)
        path=self.root/'two pages.pdf'
        with path.open('wb') as f:writer.write(f)
        doc=extract(path)
        self.assertEqual(doc.sections,(('Page 1','Fixed costs'),('Page 2','Variable costs')))
        self.assertIn('physical PDF pages',doc.warnings)
        key=self.core.import_document(path)
        self.assertEqual(self.core.knowledge.search('Variable',key)[0]['location'],'Page 2')
        writer.encrypt('example')
        with path.open('wb') as f:writer.write(f)
        with self.assertRaises(ValueError):extract(path)

    def test_no_consent_restricted_budget_and_no_match(self):
        key=self.core.import_document(self.path)
        with self.assertRaises(Blocked):self.core.prepare_knowledge(self.key,'Flour',key)
        self.authorize()
        with self.assertRaisesRegex(ValueError,'Restricted'):self.core.prepare_knowledge(self.key,'Flour',key)
        with self.assertRaisesRegex(ValueError,'No eligible'):self.core.prepare_knowledge(self.key,'Flour')
        self.core.document_metadata(key,'study/accounting','public')
        with self.assertRaises(ValueError):self.core.prepare_knowledge(self.key,'spectroscopy',key)
        self.core.set_budget(1,50000);self.core.ask(self.key,'What is ACID?')
        with self.assertRaises(Blocked):self.core.prepare_knowledge(self.key,'Flour',key)
        self.assertEqual(len(self.adapter.calls),1)

    def test_approved_review_isolated_sources_and_cancel(self):
        key=self.shareable();self.authorize()
        self.core.knowledge.add('Unshared document','Flour SECRET_UNSHARED_MARKER.')
        self.core.ask(self.key,'Explain MVC.')
        self.assertIn('cancelled',self.cli(f'/knowledge-ask --document {key} Explain flour.',False))
        self.assertEqual(len(self.adapter.calls),1)
        review=self.core.prepare_knowledge(self.key,'Explain flour.',key)
        self.adapter.answers=['Flour varies with output. [K1]']
        result=self.core.ask_knowledge(self.key,review,confirmed=True)
        self.assertEqual(result.calls,(MODELS['luna'],))
        self.assertIn('Reviewed excerpts',result.text)
        prompt=self.adapter.calls[-1][1]
        self.assertEqual(json.loads(prompt.split('Context and current request (JSON): ',1)[1])['request'],review.payload)
        self.assertNotIn('SECRET_UNSHARED_MARKER',prompt)
        self.assertNotIn('Explain MVC.',prompt)
        self.assertNotIn(str(self.root),prompt)
        self.assertEqual(self.core.memory.sources(self.key)[0]['doc_id'],key)
        self.assertEqual(self.core.memory.history(self.key)[-1]['cloud_context'],'none')
        self.core.ask(self.key,'What is ACID?')
        self.assertNotIn('Flour changes',self.adapter.calls[-1][1])

    def test_snapshot_stale_and_wrong_session(self):
        key=self.shareable();self.authorize()
        review=self.core.prepare_knowledge(self.key,'Flour',key)
        with self.assertRaises(Blocked):self.core.ask_knowledge(self.key,review)
        with self.assertRaises(Blocked):self.core.ask_knowledge(self.core.new(),review,confirmed=True)
        with self.assertRaises(Blocked):self.core.ask_knowledge(self.key,replace(review,payload='tampered'),confirmed=True)
        self.core.document_metadata(key,'new category','personal')
        with self.assertRaises(Blocked):self.core.ask_knowledge(self.key,review,confirmed=True)
        review=self.core.prepare_knowledge(self.key,'Flour',key)
        self.core.consent(self.key,False)
        with self.assertRaises(Blocked):self.core.ask_knowledge(self.key,review,confirmed=True)
        self.assertEqual(self.adapter.calls,[])

    def test_refresh_restricts_preserves_identity_and_reindexes(self):
        key=self.shareable();self.authorize()
        review=self.core.prepare_knowledge(self.key,'Flour',key)
        self.core.ask_knowledge(self.key,review,confirmed=True)
        new=self.root/'replacement.txt';new.write_text('Electricity varies with activity.',encoding='utf-8')
        self.assertIn('Refresh cancelled',self.cli(f'/document-refresh {key} "{new}"',False))
        self.assertIn('Document refreshed',self.cli(f'/document-refresh {key} "{new}"'))
        doc=self.core.knowledge.get(key)
        self.assertEqual((doc['title'],doc['category'],doc['visibility']),('sample course','study/accounting','restricted'))
        self.assertEqual(self.core.knowledge.search('Flour',key),[])
        self.assertEqual(self.core.knowledge.search('Electricity',key)[0]['source_type'],'txt')
        self.assertTrue(self.core.memory.get(self.key)['private'])
        self.assertTrue(self.path.exists());self.assertTrue(new.exists())
        self.assertEqual(len(self.adapter.calls),1)

    def test_delete_lock_and_metadata_downgrade(self):
        key=self.shareable();self.authorize()
        self.core.ask_knowledge(self.key,self.core.prepare_knowledge(self.key,'Flour',key),confirmed=True)
        self.assertIn('Removal cancelled',self.cli(f'/document-delete {key}',False))
        self.core.document_metadata(key,'study/accounting','restricted')
        self.assertTrue(self.core.memory.get(self.key)['private'])
        self.cli(f'/document-delete {key}')
        self.assertEqual(self.core.knowledge.search('Flour'),[])
        self.assertEqual(self.core.knowledge.list(),[])
        self.assertTrue(self.path.exists())
        self.assertEqual(len(self.core.memory.history(self.key)),1)

    def test_category_scope_and_invalid_options(self):
        key=self.shareable();self.authorize()
        self.core.knowledge.add('Other','Flour is an unrelated keyword.',category='other',visibility='personal')
        review=self.core.prepare_knowledge(self.key,'Flour',category='study/accounting')
        self.assertNotIn('unrelated keyword',review.payload)
        self.assertIn('Flour changes',review.payload)
        self.assertIn('cancelled',self.cli('/knowledge-ask --category study/accounting Flour',False))
        for query in ('/search --document','/search --category study/accounting','/search --unknown value query'):
            with self.assertRaises(ValueError):self.cli(query)
        self.assertEqual(self.adapter.calls,[])

    def test_screening_and_no_escalation(self):
        key=self.shareable();self.authorize()
        self.core.knowledge.add('Synthetic', 'Flour password is fictional.',visibility='personal')
        review=self.core.prepare_knowledge(self.key,'Flour')
        self.assertNotIn('password',review.payload)
        evidence=json.loads(review.payload.split('\n',1)[1])['reviewed_excerpts']
        self.assertLessEqual(len(json.dumps(evidence,ensure_ascii=True,indent=2)),MAX_REFERENCE_CHARS)
        self.adapter.answers=['BEZZ_ROUTE_V1 {"tier":"sol"}']
        with self.assertRaises(Blocked):self.core.ask_knowledge(self.key,review,confirmed=True)
        self.assertEqual(len(self.adapter.calls),1)

    def test_studies_variants_without_unrelated_fallback(self):
        fact=self.core.personal.add('goals','Finish the sample accounting course.',domain='study')
        for query in ('Help me plan my studies.','Help me plan my study schedule.','Organizza i miei studi.','I am studying.'):
            with self.subTest(query=query):
                self.assertEqual(rank(self.core.personal.catalog(),query,'study')[0]['id'],fact['id'])
        self.assertEqual(rank(self.core.personal.catalog(),'quantum spectroscopy','study'),[])
        self.assertEqual(rank(self.core.personal.catalog(),'accounting','business'),[])

    def test_existing_database_migration(self):
        import sqlite3
        path=self.root/'legacy.sqlite3'
        with closing(sqlite3.connect(path)) as db, db:
            db.executescript("CREATE TABLE documents (id TEXT PRIMARY KEY,title TEXT NOT NULL,content TEXT NOT NULL,created TEXT NOT NULL,chunks INTEGER NOT NULL); INSERT INTO documents VALUES ('legacy','Old','old text','2020',1);")
        lib=Knowledge(path)
        self.assertEqual(lib.get('legacy')['visibility'],'restricted')
        self.assertEqual(lib.get('legacy')['content'],'old text')
        self.assertIn('updated',lib.get('legacy'))
        self.assertEqual(Knowledge(path).get('legacy')['id'],'legacy')
