"""Synthetic local memory tests. No network, provider credentials or real user data."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bezzbrainos.cli import command
from bezzbrainos.runtime.core import Core
from bezzbrainos.storage.memory import Memory
from bezzbrainos.storage.personal_memory import PersonalMemory
from tests.test_bezz_core import FakeAdapter


class StructuredMemoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name) / 'data'
        self.adapter = FakeAdapter()
        self.core = Core(self.data, self.adapter)
        self.key = self.core.new('Synthetic session')
        self.personal = self.core.personal

    def cli(self, line, approve=False):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), patch('bezzbrainos.cli.confirm', return_value=approve):
            self.assertEqual(command(self.core, self.key, line), (self.key, True))
        return buf.getvalue()

    def test_legacy_rows_default_general_without_rewrite(self):
        fact = self.personal.add('goals', 'Learn a fictional language.')
        with self.core.memory.connect() as db:
            db.execute('DROP TABLE personal_fact_details')
        reopened = PersonalMemory(Memory(self.data / 'conversations.sqlite3'))
        self.assertEqual(reopened.get(fact['id']), fact)
        self.assertEqual(reopened.describe(fact['id'])['domain'], 'general')
        self.assertEqual(reopened.describe(fact['id'])['manual_source'], 1)

    def test_domain_and_category_filter_combined_with_search(self):
        a = self.personal.add('goals', 'Study sample accounting.', domain='study')
        self.personal.add('preferences', 'Study sample exercises.', domain='study')
        self.personal.add('goals', 'Study sample market.', domain='business')
        self.assertEqual([x['id'] for x in self.personal.catalog(domain='study', category='goals', query='ACCOUNTING')], [a['id']])
        self.assertEqual(len(self.personal.catalog(category='goals')), 2)
        self.assertEqual(len(self.personal.catalog(query='SAMPLE')), 3)

    def test_domains_persist_and_do_not_change_raw_fact_shape(self):
        fact = self.personal.add('goals', 'Complete synthetic module.', domain='study')
        reopened = Core(self.data, self.adapter)
        self.assertEqual(reopened.personal.describe(fact['id'])['domain'], 'study')
        self.assertEqual(reopened.personal.get(fact['id']), fact)
        self.assertNotIn('domain', reopened.personal.list()[0])

    def test_duplicate_cannot_silently_change_domain(self):
        f = self.personal.add('goals', 'Example objective.', domain='study')
        self.assertEqual(self.personal.add('goals', 'Example objective.', domain='study')['id'], f['id'])
        with self.assertRaises(ValueError):
            self.personal.add('goals', 'Example objective.', domain='work')
        self.assertEqual(self.personal.describe(f['id'])['domain'], 'study')
        self.assertEqual(len(self.personal.list()), 1)

    def test_invalid_domain_and_edit_collision_atomic(self):
        a = self.personal.add('goals', 'First objective.', domain='study')
        b = self.personal.add('goals', 'Second objective.', domain='work')
        for domain in ('invalid', ''):
            with self.assertRaises(ValueError):
                self.personal.edit(a['id'], 'goals', 'Changed', 'restricted', domain=domain)
        with self.assertRaises(ValueError):
            self.personal.edit(a['id'], 'goals', b['content'], 'restricted', domain='life')
        self.assertEqual(self.personal.get(a['id']), a)
        self.assertEqual(self.personal.describe(a['id'])['domain'], 'study')

    def test_manual_edit_keeps_provenance_and_restricts_history(self):
        self.core.memory.append(self.key, 'I prefer concise answers.', 'Saved.', 'local', 'python/execution-engine', 0, learn_personal=True)
        fact = self.personal.list()[0]
        self.assertEqual(self.personal.describe(fact['id'])['turn_sources'], 1)
        self.personal.edit(fact['id'], 'preferences', 'Prefer short examples.', 'restricted', domain='study')
        info = self.personal.describe(fact['id'])
        self.assertEqual((info['turn_sources'], info['manual_source'], info['domain']), (1, 1, 'study'))
        self.assertTrue(self.core.memory.get(self.key)['private'])
        self.core.memory.delete(self.key)
        self.assertEqual(self.personal.describe(fact['id'])['turn_sources'], 0)
        self.assertEqual(self.personal.describe(fact['id'])['domain'], 'study')

    def test_delete_cascades_metadata_but_preserves_chat(self):
        fact = self.personal.add('goals', 'Example target.', domain='life')
        self.core.memory.append(self.key, 'List my saved goals', 'Example target.', 'local', 'python/execution-engine', 0, personal_items=[fact])
        self.personal.delete(fact['id'])
        self.assertEqual(self.personal.catalog(), [])
        self.assertTrue(self.core.memory.get(self.key)['private'])
        self.assertEqual(self.core.memory.history(self.key)[0]['answer'], 'Example target.')
        with self.core.memory.connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM personal_fact_details').fetchone()[0], 0)

    def test_cli_add_search_show_edit_and_forget(self):
        self.assertIn('Saved locally:', self.cli('/remember study/goals Finish sample module.'))
        fact = self.personal.catalog()[0]; key = fact['id']
        self.assertIn('study/goals', self.cli('/memory study/goals'))
        self.assertIn('Finish sample', self.cli('/memory-search SAMPLE'))
        self.assertIn('"manual_source": 1', self.cli('/memory-show '+key))
        self.cli('/memory-edit '+key+' work/goals Revised objective.')
        self.assertEqual(self.personal.describe(key)['domain'], 'study')
        self.cli('/memory-edit '+key+' work/goals Revised objective.', approve=True)
        self.assertEqual(self.personal.describe(key)['domain'], 'work')
        self.cli('/forget '+key)
        self.assertEqual(len(self.personal.catalog()), 1)
        self.cli('/forget '+key, approve=True)
        self.assertEqual(self.personal.catalog(), [])
        self.assertEqual(self.adapter.calls, [])
        self.assertEqual(self.core.budget()['calls_started'], 0)
        self.assertEqual(self.core.memory.history(self.key), [])

    def test_cli_legacy_remember_and_category_filter(self):
        self.cli('/remember preferences Prefer short fictional examples.')
        self.assertIn('general/preferences', self.cli('/memory all/preferences'))
        self.assertIn('Local memories: 0', self.cli('/memory work'))

    def test_public_prompt_does_not_receive_memory_or_domain(self):
        self.personal.add('goals', 'SYNTHETIC_MEMORY_MARKER', domain='study')
        self.core.consent(self.key, True, 'sol', confirmed=True)
        self.core.ask(self.key, 'Explain MVC.')
        prompt = self.adapter.calls[-1][1]
        self.assertNotIn('SYNTHETIC_MEMORY_MARKER', prompt)
        self.assertNotIn('personal_fact_details', prompt)

    def test_local_retrieval_uses_original_fact_rows(self):
        self.personal.add('goals', 'Fictional objective.', domain='business')
        self.assertIn('Fictional objective.', self.core.ask(self.key, 'List my saved goals').text)
        self.assertEqual(self.adapter.calls, [])
