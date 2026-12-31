"""Local ledger and routing regression tests; never call a real provider."""
from pathlib import Path
import tempfile
import time
import unittest
from bezzbrainos.runtime.core import Core, Blocked, PYTHON
from bezzbrainos.runtime.model_registry import MODELS
from bezzbrainos.runtime.adaptive_quota import eligible_tiers, charged_tokens
from bezzbrainos.ide_bridge import dispatch
from tests.test_bezz_core import FakeAdapter, USAGE
from tests.test_model_router import frame

class AdaptiveQuotaTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)/'data'
        self.adapter = FakeAdapter()
        self.core = Core(self.data,self.adapter)
        self.key = self.core.new()
        self.core.consent(self.key,True,'astra',confirmed=True)

    def seed(self, tier='luna', tokens=1000, age=0, unknown=False, suffix='seed'):
        usage = dict(USAGE,tokens=dict(USAGE['tokens'],input=tokens,output=0))
        model=MODELS.get(tier,tier)
        self.core.ledger.begin(suffix,'cloud',model,'synthetic')
        self.core.ledger.finish(suffix,'failed' if unknown else 'completed',1,None if unknown else usage)
        with self.core.memory.connect() as db:
            db.execute('UPDATE execution_usage SET started=? WHERE id=?',(time.time()-age,suffix))

    def tiers(self,before=True):
        return eligible_tiers(self.core.budget(),['terra','sol','astra'],before_luna=before)

    def test_default_and_persistence(self):
        a=self.core.adaptive_quota
        self.assertEqual(a.settings(),{'profile':'balanced','limit_5h':0,'limit_7d':0})
        a.configure(profile='saver',limit_5h=90000,limit_7d=400000)
        c=Core(self.data,self.adapter)
        self.assertEqual(c.adaptive_quota.settings(),{'profile':'saver','limit_5h':90000,'limit_7d':400000})
        self.assertEqual(c.session_policy(self.key)['tier'],'astra')
        self.assertEqual(self.adapter.calls,[])

    def test_invalid_settings_leave_old_intact(self):
        a=self.core.adaptive_quota
        for kw in [{'profile':'unlimited'},{'limit_5h':True},{'limit_7d':-1},{'limit_5h':10**10}]:
            with self.assertRaises(ValueError):a.configure(**kw)
        self.assertEqual(a.settings(),{'profile':'balanced','limit_5h':0,'limit_7d':0})

    def test_rolling_counts_and_expiry(self):
        self.seed('sol',100,age=10,suffix='new')
        self.seed('terra',100,age=6*3600,suffix='older')
        self.seed('astra',100,age=8*86400,suffix='expired')
        a=self.core.budget()['adaptive'];w=a['windows']
        self.assertEqual(w['5h']['units'],2000);self.assertEqual(w['5h']['attempts'],1)
        self.assertEqual(w['7d']['units'],3000);self.assertEqual(w['7d']['attempts'],2)
        self.assertEqual(a['sample_counts']['astra'],0)

    def test_partial_and_unknown_model_conservative(self):
        self.seed('unknown-model',unknown=True,suffix='unknown')
        a=self.core.budget()['adaptive']
        self.assertEqual(a['windows']['5h']['units'],12000*80)
        self.assertEqual(a['windows']['5h']['unknown_runs'],1)
        self.assertEqual(charged_tokens('[]'),(12000,False))

    def test_estimates_cold_and_quantile(self):
        self.assertEqual(self.core.budget()['adaptive']['estimates_raw']['sol'],4000)
        for i,v in enumerate([1000,3000,5000,9000]):self.seed('sol',v,suffix=str(i))
        a=self.core.budget()['adaptive']
        self.assertEqual(a['estimates_raw']['sol'],5000);self.assertEqual(a['sample_counts']['sol'],4)

    def test_saver_ceiling_does_not_change_consent(self):
        self.core.adaptive_quota.configure(profile='saver')
        self.assertEqual(self.tiers(),['terra','sol'])
        r=self.core.ask(self.key,'Explain MVC.')
        self.assertTrue(r.quota_limited);self.assertEqual(r.quota_tiers,('terra','sol'))
        self.assertNotIn('weight 80',self.adapter.calls[0][1])
        self.assertEqual(self.core.session_policy(self.key)['tier'],'astra')

    def test_daily_pressure_restricts_worker_tiers(self):
        self.core.set_budget(50,100000)
        for i in range(7): self.seed(tokens=10000,suffix=f'pressure-{i}')
        self.seed(tokens=1000)
        self.assertEqual(self.tiers(),['terra'])
        self.seed(tokens=20000,suffix='more')
        self.assertEqual(self.tiers(),[])
        r=self.core.ask(self.key,'Explain MVC.')
        self.assertEqual(r.calls,(MODELS['luna'],));self.assertTrue(r.quota_limited)
        self.assertIn('Never request an unavailable tier',self.adapter.calls[0][1])

    def test_weighted_forecast_and_attempt_reserve(self):
        self.core.set_weighted_budget(55000)
        self.assertEqual(self.tiers(),['terra'])
        self.core.set_budget(2,50000)
        self.assertEqual(self.tiers(),[])
        self.core.adaptive_quota.configure(profile='off')
        self.assertEqual(self.tiers(),['terra','sol','astra'])

    def test_recheck_after_luna_refuses_worker_without_retry(self):
        class LargeRouter(FakeAdapter):
            def __call__(self,model,prompt):
                from bezzbrainos.providers.model_adapter import Response
                self.calls.append((model,prompt))
                return Response(frame(),dict(USAGE,tokens=dict(USAGE['tokens'],input=45000)))
        a=LargeRouter();self.core.adapter=a
        self.assertIn('sol',self.tiers())
        with self.assertRaisesRegex(Blocked,'Escalation declined'):
            self.core.ask(self.key,'Analyze strategic risks.')
        self.assertEqual(len(a.calls),1);self.assertEqual(self.core.memory.history(self.key),[])

    def test_unavailable_tier_never_dispatched(self):
        self.core.adaptive_quota.configure(profile='saver')
        self.adapter.answers=[frame('astra',effort='high')]
        with self.assertRaises(Blocked):self.core.ask(self.key,'Analyze strategic risks.')
        self.assertEqual(len(self.adapter.calls),1)

    def test_rolling_hard_limit_even_off_local_fast_path(self):
        self.core.adaptive_quota.configure(profile='off',limit_5h=1000)
        self.seed(tokens=1000)
        self.assertFalse(self.core.budget()['allowed'])
        with self.assertRaises(Blocked):self.core.ask(self.key,'Explain MVC.')
        self.assertEqual(self.core.ask(self.key,'3*57?').model,PYTHON)
        self.assertEqual(self.adapter.calls,[])

    def test_reviewed_evidence_still_luna_only(self):
        r=self.core.ask(self.key,'Explain this selection.',share_current=True,confirmed=True)
        self.assertEqual(r.calls,(MODELS['luna'],));self.assertEqual(r.quota_tiers,())
        self.assertFalse(r.quota_limited)

    def test_bridge_profile_requires_confirmation_and_preserves_limits(self):
        self.core.adaptive_quota.configure(limit_5h=20000)
        with self.assertRaises(ValueError):dispatch(self.core,{'op':'quota_profile','profile':'off','confirmed':False})
        with self.assertRaises(ValueError):dispatch(self.core,{'op':'quota_profile','profile':[],'confirmed':True})
        r=dispatch(self.core,{'op':'quota_profile','profile':'off','confirmed':True})
        self.assertEqual(r['adaptive']['profile'],'off');self.assertEqual(r['adaptive']['windows']['5h']['limit'],20000)
        self.assertEqual(self.adapter.calls,[])
