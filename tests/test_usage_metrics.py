import json
import unittest
from bezzbrainos.storage.usage_metrics import observe_usage


def event(kind, part, session='s'):
    return {'type': kind, 'sessionID': session, 'part': part}


def finish(key='f', **overrides):
    t = {'input': 100, 'output': 20, 'reasoning': 3, 'cache': {'read': 40, 'write': 0}}
    t.update(overrides)
    return event('step_finish', {'id': key, 'tokens': t})


def observe(*items):
    return observe_usage('\n'.join(json.dumps(x) for x in items))


class UsageMetricsTests(unittest.TestCase):
    def setUp(self):
        self.start = event('step_start', {'id': 'a'})
        self.text = event('text', {'id': 'p', 'text': 'Complete'})

    def test_observed_counts_and_deduplication(self):
        f = finish()
        u = observe(self.start, self.start, f, f, self.text)
        self.assertEqual(u['status'], 'observed')
        self.assertEqual(u['started_steps'], 1)
        self.assertEqual(u['finished_steps'], 1)
        self.assertEqual(u['tokens'], {'input':100, 'output':20, 'reasoning':3, 'cache_read':40, 'cache_write':0})

    def test_multiple_steps(self):
        u = observe(self.start, event('step_start', {'id':'b'}), finish(), finish('g'), self.text)
        self.assertEqual(u['status'], 'observed')
        self.assertEqual(u['tokens']['input'], 200)

    def test_missing_finish_is_unknown(self):
        u = observe(self.start, self.text)
        self.assertEqual(u['status'], 'unavailable')
        self.assertTrue(all(x is None for x in u['tokens'].values()))

    def test_partial_run(self):
        u = observe(self.start, event('step_start', {'id':'b'}), finish(), self.text)
        self.assertEqual(u['status'], 'partial')
        self.assertEqual(u['tokens']['input'], 100)

    def test_missing_counter_and_invalid_values(self):
        u = observe(self.start, finish(reasoning=None, output=-1, cache={'read':True}), self.text)
        self.assertEqual(u['status'], 'partial')
        for k in ('reasoning','output','cache_read','cache_write'):
            self.assertIsNone(u['tokens'][k])

    def test_different_session_not_included(self):
        foreign = finish('g'); foreign['sessionID']='other'
        u = observe(self.start, finish(), foreign, self.text)
        self.assertEqual(u['status'], 'partial')
        self.assertEqual(u['tokens']['input'], 100)

    def test_conflicting_duplicates_not_summed(self):
        u = observe(self.start, finish(), finish(input=200), self.text)
        self.assertEqual(u['status'], 'unavailable')
        self.assertIsNone(u['tokens']['input'])

    def test_invalid_or_unbound_stream(self):
        self.assertIsNone(observe_usage('not json'))
        self.assertIsNone(observe(self.start, finish()))

