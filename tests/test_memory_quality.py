"""Local memory hygiene: suggestions, explicit freshness and no provider calls."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
from contextlib import redirect_stdout
import io
import tempfile
import unittest
from unittest.mock import patch
from bezzbrainos.storage.memory_quality import audit, format_report, parse_scope, MAX_FINDINGS
from bezzbrainos.runtime.core import Core
from bezzbrainos.ide_bridge import dispatch
from bezzbrainos.cli import command
from tests.test_library_bridge import Fake


NOW=datetime(2026,1,1,tzinfo=timezone.utc)


def row(i, text, domain='study', category='preferences', age=0, **extra):
    return {'id':str(i),'domain':domain,'category':category,'content':text,
            'updated':(NOW-timedelta(days=age)).isoformat(),'reviewed_at':None,**extra}


class QualityRulesTests(unittest.TestCase):
    def test_duplicates_and_scope(self):
        rows=[row(1,'I prefer learning database concepts through practical examples.'),
              row(2,'Prefer learning database concepts through practical examples.'),
              row(3,'Prefer learning database concepts through practical examples.',domain='work'),
              row(4,'Prefer learning database concepts through practical examples.',category='goals'),
              row(5,'I prefer visiting museums on holiday.')]
        result=audit(rows,now=NOW)
        self.assertEqual(result['counts'],{'possible_duplicate':1,'possible_conflict':0,'review_due':0})
        self.assertEqual(result['findings']['possible_duplicate'][0]['ids'],['1','2'])
        self.assertEqual(audit(rows,domain='work',now=NOW)['scanned'],1)

    def test_conflicts_english_italian_and_numeric(self):
        rows=[row(1,'I prefer learning through practical examples.'),row(2,"I don't prefer learning through practical examples."),
              row(3,'Preferisco studiare attraverso esercizi pratici.'),row(4,'Non preferisco studiare attraverso esercizi pratici.'),
              row(5,'I plan to study accounting 8 hours weekly.',category='goals'),row(6,'I plan to study accounting 12 hours weekly.',category='goals')]
        result=audit(rows,now=NOW)
        self.assertEqual({tuple(f['ids']) for f in result['findings']['possible_conflict']},{('1','2'),('3','4'),('5','6')})
        self.assertEqual(result['counts']['possible_duplicate'],0)

    def test_different_numeric_units_and_ambiguous_polarity_not_equated(self):
        rows=[row(1,'I prefer studying 3.5 hours every day.'),row(2,'I prefer studying 35 minutes every day.'),
              row(3,'I prefer learning through practical examples.'),row(4,'I prefer not only learning through practical examples.')]
        result=audit(rows,now=NOW)
        self.assertEqual(result['counts']['possible_conflict'],0)
        self.assertEqual(result['counts']['possible_duplicate'],0)

    def test_age_threshold_reviewed_at_and_bad_dates(self):
        rows=[row(1,'A current plan',age=89),row(2,'An older plan',age=90),
              row(3,'A reaffirmed plan',age=150,reviewed_at=(NOW-timedelta(days=1)).isoformat()),
              row(4,'An old imported statement',updated='invalid'),row(5,'A future date',updated=(NOW+timedelta(days=1)).isoformat())]
        result=audit(rows,now=NOW)
        self.assertEqual({f['ids'][0] for f in result['findings']['review_due']},{'2','4','5'})
        self.assertIn('not proof of obsolescence',format_report(result))
        self.assertEqual(audit(rows,days=365,now=NOW)['counts']['review_due'],2)

    def test_caps_and_scope_validation(self):
        rows=[row(i,'I prefer practical learning examples.',age=100) for i in range(60)]
        result=audit(rows,now=NOW)
        self.assertEqual(result['counts']['possible_duplicate'],1770)
        self.assertEqual(len(result['findings']['possible_duplicate']),MAX_FINDINGS)
        self.assertEqual(result['counts']['review_due'],60)
        self.assertIn('1770 (showing 50)',format_report(result))
        self.assertEqual(parse_scope(''),(None,90));self.assertEqual(parse_scope('study 30'),('study',30));self.assertEqual(parse_scope('all 180'),(None,180))
        for arg in ['bad','study 0','study 3651','study 1.5','study 5 extra']:
            with self.assertRaises(ValueError):parse_scope(arg)
        for days in (True,1.5,None):
            with self.assertRaises(ValueError):audit([],days=days,now=NOW)

    def test_inert_report_and_no_change_to_input(self):
        r=row(1,'A statement with \x1b and \u202e control characters.',age=120)
        result=audit([r],now=NOW)
        report=format_report(result)
        self.assertNotIn('\x1b',report);self.assertNotIn('\u202e',report)
        self.assertIn('\x1b',r['content'])
        self.assertEqual(result['counts']['review_due'],1)


class QualityIntegrationTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)/'data';self.fake=Fake();self.core=Core(self.root,self.fake)
        self.key=self.core.new('Synthetic review')
        self.fact=self.core.personal.add('preferences','I prefer learning through practical examples.',domain='study')['id']

    def call(self,op,**kw): return dispatch(self.core,dict(op=op,**kw))

    def cli(self,line,answer='yes'):
        buf=io.StringIO()
        with redirect_stdout(buf),patch('builtins.input',return_value=answer):
            self.assertEqual(command(self.core,self.key,line),(self.key,True))
        return buf.getvalue()

    def old(self):
        with self.core.memory.connect() as db:
            db.execute('UPDATE personal_facts SET updated=? WHERE id=?',('2020-01-01T00:00:00+00:00',self.fact))

    def test_audit_and_reaffirm_cli_preserve_content_policy_history_and_quota(self):
        self.old();before=self.core.personal.describe(self.fact);budget=self.core.budget()
        self.assertIn('Review Due: 1',self.cli('/memory-audit study 30'))
        self.assertEqual(before,self.core.personal.describe(self.fact))
        self.assertIn('cancelled',self.cli('/memory-reaffirm '+self.fact,'no'))
        self.assertEqual(before,self.core.personal.describe(self.fact))
        self.assertIn('Reaffirmed locally',self.cli('/memory-reaffirm '+self.fact))
        after=self.core.personal.describe(self.fact)
        self.assertIsNotNone(after.pop('reviewed_at'));before.pop('reviewed_at')
        self.assertEqual(after,before)
        self.assertIn('Review Due: 0',self.cli('/memory-audit study 30'))
        self.assertEqual(self.core.memory.history(self.key),[])
        self.assertEqual(self.core.budget(),budget);self.assertEqual(self.fake.calls,[])
        self.assertFalse(self.core.memory.get(self.key)['private'])

    def test_bridge_requires_exact_snapshot_and_confirmation(self):
        self.old();r=self.call('memory_catalog')['rows'][0]
        self.assertIn('Review Due: 1',self.call('memory_audit',domain='study',days=90)['report'])
        for extra in ({'confirmed':False},{'confirmed':'yes'},{'confirmed':True,'snapshot':'stale'}):
            with self.assertRaises(ValueError): self.call('memory_reaffirm',**{**dict(id=r['id'],snapshot=r['snapshot'],confirmed=True),**extra})
        result=self.call('memory_reaffirm',id=r['id'],snapshot=r['snapshot'],confirmed=True)
        self.assertNotEqual(result['snapshot'],r['snapshot']);self.assertIsNotNone(result['reviewed_at'])
        with self.assertRaises(ValueError):self.call('memory_reaffirm',id=r['id'],snapshot=r['snapshot'],confirmed=True)
        with self.assertRaises(ValueError):self.call('memory_audit',domain=None,days=90,extra=True)
        self.assertEqual(self.fake.calls,[])

    def test_edit_invalidates_review_and_deletion_cascades(self):
        old=self.core.personal.describe(self.fact)
        with self.assertRaises(ValueError):self.core.personal.reaffirm(self.fact,old)
        self.core.personal.reaffirm(self.fact,old,confirmed=True)
        self.core.personal.edit(self.fact,'preferences','Prefer short examples.','restricted',domain='study')
        self.assertIsNone(self.core.personal.describe(self.fact)['reviewed_at'])
        with self.assertRaises(ValueError):self.core.personal.reaffirm(self.fact,old,confirmed=True)
        self.core.personal.reaffirm(self.fact,self.core.personal.describe(self.fact),confirmed=True)
        self.core.personal.delete(self.fact)
        with self.core.memory.connect() as db:self.assertEqual(db.execute('SELECT COUNT(*) FROM personal_fact_reviews').fetchone()[0],0)
        self.assertEqual(self.fake.calls,[])

    def test_additive_schema_preserves_old_records_and_reaffirmation_persists(self):
        old=self.core.personal.describe(self.fact)
        with self.core.memory.connect() as db:db.execute('DROP TABLE personal_fact_reviews')
        self.core=Core(self.root,self.fake)
        self.assertEqual(self.core.personal.describe(self.fact),old)
        row=self.core.personal.reaffirm(self.fact,old,confirmed=True)
        self.core=Core(self.root,self.fake)
        self.assertEqual(self.core.personal.describe(self.fact),row)

    def test_reaffirm_does_not_authorize_or_change_reviewed_cloud_evidence(self):
        self.core.consent(self.key,True,'sol',confirmed=True)
        review=self.core.prepare_memory(self.key,'learning practical examples','study')
        self.core.personal.reaffirm(self.fact,self.core.personal.describe(self.fact),confirmed=True)
        self.assertEqual(self.core.prepare_memory(self.key,'learning practical examples','study'),review)
        self.assertEqual(self.core.personal.describe(self.fact)['visibility'],'restricted')
        self.core.ask(self.key,'What is ACID?')
        self.assertNotIn('I prefer learning',self.fake.calls[-1][1])
