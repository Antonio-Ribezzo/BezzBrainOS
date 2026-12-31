"""Synthetic memory retrieval, reviewed sharing and privacy regressions."""
import contextlib
from dataclasses import replace
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bezzbrainos.cli import command
from bezzbrainos.runtime.core import Core, Blocked
from bezzbrainos.providers.model_adapter import MODELS
from bezzbrainos.storage.memory_retrieval import rank, query_scope
from bezzbrainos.storage.personal_memory import MAX_CONTEXT
from tests.test_bezz_core import FakeAdapter


class MemoryRetrievalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.adapter = FakeAdapter()
        self.core = Core(Path(tmp.name) / 'data', self.adapter)
        self.key = self.core.new('Synthetic review')
        self.core.consent(self.key, True, 'sol', confirmed=True)
        self.fact = self.core.personal.add('goals', 'Complete the sample accounting module.', domain='study')
        self.other = self.core.personal.add('ideas', 'Build a fictional inventory tool.', domain='business')
        self.query = 'Plan accounting study'

    def cli(self, line, approve=False):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), patch('bezzbrainos.cli.confirm', return_value=approve):
            self.assertEqual(command(self.core, self.key, line), (self.key, True))
        return buf.getvalue()

    def review(self):
        return self.core.prepare_memory(self.key, self.query, 'study')

    def test_scoped_rank_and_no_unrelated_match(self):
        matches = rank(self.core.personal.catalog(), self.query, 'study')
        self.assertEqual([x['id'] for x in matches], [self.fact['id']])
        self.assertEqual(rank(self.core.personal.catalog(), 'quantum spectroscopy'), [])
        self.assertEqual(rank(self.core.personal.catalog(), 'accounting', 'business'), [])

    def test_italian_domain_and_accent_normalization(self):
        fact = self.core.personal.add('goals', 'Studiare contabilità industriale.', domain='study')
        matches = rank(self.core.personal.catalog(), 'Contabilita esame', 'study')
        self.assertEqual(matches[0]['id'], fact['id'])
        self.assertEqual(query_scope('--domain study Contabilità'), ('Contabilità', 'study'))
        for query in ('', '--domain unknown accounting', '--domain study'):
            with self.assertRaises(ValueError):
                query_scope(query)

    def test_local_find_and_cancel_never_call_or_save(self):
        self.assertIn(self.fact['id'], self.cli('/memory-find --domain study accounting'))
        text = self.cli('/memory-ask --domain study '+self.query)
        self.assertIn(self.fact['content'], text)
        self.assertIn('cancelled', text)
        self.assertNotIn(self.other['content'], text)
        self.assertEqual(self.adapter.calls, [])
        self.assertEqual(self.core.memory.history(self.key), [])

    def test_approved_snapshot_luna_only_nonreusable_and_linked(self):
        self.core.ask(self.key, 'Explain MVC.')
        self.adapter.answers = ['A study plan.']
        review = self.review()
        result = self.core.ask_memory(self.key, review, confirmed=True)
        self.assertEqual(result.calls, (MODELS['luna'],))
        prompt = self.adapter.calls[-1][1]
        self.assertEqual(json.loads(prompt.split('Context and current request (JSON): ', 1)[1])['request'], review.payload)
        self.assertNotIn(self.other['content'], prompt)
        self.assertNotIn('Explain MVC.', prompt)
        self.assertEqual(self.core.memory.history(self.key)[-1]['cloud_context'], 'none')
        self.assertEqual(self.core.personal.usage(self.key)[0]['fact_id'], self.fact['id'])
        self.core.personal.reconcile()
        self.assertFalse(self.core.memory.get(self.key)['private'])
        self.core.ask(self.key, 'What is ACID?')
        self.assertNotIn(self.fact['content'], self.adapter.calls[-1][1])
        self.core.personal.delete(self.fact['id'])
        self.assertTrue(self.core.memory.get(self.key)['private'])

    def test_stale_review_and_wrong_session_rejected(self):
        review = self.review()
        with self.assertRaises(Blocked):
            self.core.ask_memory(self.key, review)
        with self.assertRaises(Blocked):
            self.core.ask_memory(self.core.new('Other'), review, confirmed=True)
        with self.assertRaises(Blocked):
            self.core.ask_memory(self.key, replace(review, payload='tampered'), confirmed=True)
        self.core.personal.edit(self.fact['id'], 'goals', 'Revised accounting module.', 'restricted', domain='study')
        with self.assertRaises(Blocked):
            self.core.ask_memory(self.key, review, confirmed=True)
        self.assertEqual(self.adapter.calls, [])

    def test_exclude_private_origins_and_sensitive_markers(self):
        origin = self.core.new('Private origin')
        self.core.memory.append(origin, 'I plan to study accounting.', 'Saved.', 'local', 'python/execution-engine', 0, learn_personal=True)
        self.core.memory.lock_private(origin)
        self.core.personal.add('goals', 'Accounting password is fake.', domain='study')
        review = self.core.prepare_memory(self.key, 'accounting')
        self.assertEqual(review.fact_ids, (self.fact['id'],))
        self.assertEqual(review.excluded, 2)
        self.assertNotIn('password', review.payload)
        self.assertNotIn('I plan to study accounting.', review.payload)

    def test_no_matching_memory_and_private_session(self):
        with self.assertRaises(ValueError):
            self.core.prepare_memory(self.key, 'quantum spectroscopy')
        review = self.review()
        self.core.memory.lock_private(self.key)
        with self.assertRaises(Blocked):
            self.core.ask_memory(self.key, review, confirmed=True)
        self.assertEqual(self.adapter.calls, [])

    def test_revoked_consent_and_global_budget(self):
        review = self.review()
        self.core.consent(self.key, False)
        with self.assertRaises(Blocked):
            self.core.ask_memory(self.key, review, confirmed=True)
        self.core.consent(self.key, True, 'sol', confirmed=True)
        self.core.set_budget(1, 50000)
        self.core.ask(self.key, 'Explain MVC.')
        with self.assertRaises(Blocked):
            self.core.ask_memory(self.key, review, confirmed=True)
        self.assertEqual(len(self.adapter.calls), 1)

    def test_model_escalation_is_not_authorized(self):
        self.adapter.answers = ['BEZZ_ROUTE_V1 {"tier":"sol"}']
        with self.assertRaises(Blocked):
            self.core.ask_memory(self.key, self.review(), confirmed=True)
        self.assertEqual(len(self.adapter.calls), 1)

    def test_context_bound_and_no_extra_calls(self):
        for i in range(8):
            self.core.personal.add('goals', f'Accounting {i} ' + 'x'*350, domain='study')
        review = self.review()
        evidence = json.loads(review.payload.split('\n', 1)[1])['reviewed_memory']
        self.assertLessEqual(len(evidence), 5)
        self.assertLessEqual(len(json.dumps(evidence, ensure_ascii=True, indent=2)), MAX_CONTEXT)
        self.assertEqual(self.adapter.calls, [])

    def test_private_origin_after_review_locks_recipient(self):
        origin = self.core.new('Origin')
        self.core.memory.append(origin, 'I plan to study accounting.', 'Saved.', 'local', 'python/execution-engine', 0, learn_personal=True)
        review = self.core.prepare_memory(self.key, 'accounting')
        self.core.ask_memory(self.key, review, confirmed=True)
        self.core.memory.lock_private(origin)
        self.core.personal.reconcile()
        self.assertTrue(self.core.memory.get(self.key)['private'])

    def test_ordinary_chat_does_not_inject_memory(self):
        self.core.ask(self.key, 'Explain accounting.')
        self.assertNotIn(self.fact['content'], self.adapter.calls[-1][1])
