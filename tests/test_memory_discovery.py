"""Synthetic declaration-only terminal review and privacy regressions."""
import contextlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from bezzbrainos.cli import command, confirm, review_discovery
from bezzbrainos.runtime.core import Blocked, Core
from bezzbrainos.storage.memory_discovery import discover
from tests.test_bezz_core import FakeAdapter


class MemoryDiscoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.adapter = FakeAdapter()
        self.core = Core(Path(tmp.name) / 'data', self.adapter)
        self.key = self.core.new('Synthetic discovery')
        self.message = 'I prefer learning through practical examples.'

    def review(self, text, *answers):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), patch('builtins.input', side_effect=answers):
            handled = review_discovery(self.core, self.key, text)
        return handled, buf.getvalue()

    def cli(self, line, *answers):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), patch('builtins.input', side_effect=answers):
            command(self.core, self.key, line)
        return buf.getvalue()

    def test_english_and_italian_classification(self):
        cases = [(self.message, 'study', 'preferences'),
                 ('Il mio obiettivo è completare il corso.', 'study', 'goals'),
                 ('Sto sviluppando una applicazione per una startup.', 'business', 'projects'),
                 ('I work as an engineer.', 'work', 'identity'),
                 ('Ho un’idea per un nuovo servizio.', 'general', 'ideas')]
        for text, domain, category in cases:
            with self.subTest(text=text):
                result = discover(text)
                self.assertEqual(len(result), 1)
                self.assertEqual((result[0].domain, result[0].category, result[0].content), (domain, category, text))

    def test_review_approval_local_restricted_without_history(self):
        handled, text = self.review(self.message, 'Save')
        self.assertTrue(handled)
        self.assertIn('Saved locally:', text)
        row, = self.core.personal.catalog()
        self.assertEqual((row['domain'], row['category'], row['visibility']), ('study', 'preferences', 'restricted'))
        self.assertTrue(row['manual_source'])
        self.assertEqual(row['turn_sources'], 0)
        self.assertEqual(self.core.memory.history(self.key), [])
        self.assertEqual(self.adapter.calls, [])
        self.assertEqual(self.core.budget()['calls_started'], 0)

    def test_ignore_unknown_action_and_no_mutation(self):
        for action in ('Ignore', 'no', '', 'maybe'):
            self.assertTrue(self.review(self.message, action)[0])
        self.assertEqual(self.core.personal.catalog(), [])
        self.assertEqual(self.adapter.calls, [])

    def test_edit_requires_second_confirmation(self):
        replacement = 'general/preferences Prefer short examples.'
        self.review(self.message, 'edit', replacement, 'no')
        self.assertEqual(self.core.personal.catalog(), [])
        self.review(self.message, 'edit', replacement, 'Yes')
        row, = self.core.personal.catalog()
        self.assertEqual((row['domain'], row['content']), ('general', 'Prefer short examples.'))
        self.assertEqual(self.adapter.calls, [])

    def test_edit_cancellation_and_sensitive_text(self):
        self.review(self.message, 'edit', '')
        self.review(self.message, 'edit', 'general/preferences My password is an example.')
        self.assertEqual(self.core.personal.catalog(), [])

    def test_dedup_without_overwrite_or_second_confirmation(self):
        self.core.personal.add('preferences', self.message, 'restricted', domain='general')
        before = self.core.personal.catalog()
        self.assertTrue(self.review(self.message.upper())[0])
        self.assertEqual(self.core.personal.catalog(), before)
        self.assertEqual(len(discover(self.message + ' ' + self.message)), 1)

    def test_several_declarations_individual_consent(self):
        self.review(self.message + ' I plan to finish the accounting course.', 'ignore', 'save')
        row, = self.core.personal.catalog()
        self.assertEqual(row['category'], 'goals')
        self.assertEqual(self.adapter.calls, [])

    def test_mixed_questions_quotes_code_hypothetical_and_sensitive(self):
        for text in [self.message+' Explain MVC.', self.message+' and explain MVC.',
                     'I prefer a fictional example.', '"'+self.message+'"',
                     'I prefer learning?','I prefer using my password.',
                     'Preferisco non salvare questo testo.', 'I prefer a sample.\n'+self.message,
                     'I prefer `code`.', 'I prefer learning\x1b[31m.', 'I prefer learning '+('x'*401)]:
            with self.subTest(text=text):
                self.assertEqual(discover(text), [])
        self.assertTrue(self.review(self.message+' Explain MVC.')[0])
        self.assertEqual(self.core.personal.catalog(), [])
        self.assertEqual(self.adapter.calls, [])

    def test_private_session_no_discovery(self):
        self.core.memory.lock_private(self.key)
        handled, text = self.review(self.message)
        self.assertTrue(handled)
        self.assertIn('disabled', text)
        self.assertEqual(self.core.personal.catalog(), [])
        self.assertEqual(self.adapter.calls, [])

    def test_shared_core_blocks_italian_declaration_and_ordinary_prompt_unaffected(self):
        self.core.consent(self.key, True, 'sol', confirmed=True)
        with self.assertRaises(Blocked):
            self.core.ask(self.key, 'Preferisco imparare attraverso esempi pratici.')
        self.assertEqual(self.adapter.calls, [])
        self.assertFalse(self.review('What is ACID?')[0])
        self.core.ask(self.key, 'What is ACID?')
        self.assertEqual(len(self.adapter.calls), 1)

    def test_case_insensitive_confirm_and_explicit_cloud_cancellation(self):
        for text in ('YES', 'Yes', 'yes', ' yes '):
            with contextlib.redirect_stdout(io.StringIO()), patch('builtins.input', return_value=text):
                self.assertTrue(confirm('Review'))
        self.assertIn('cancelled', self.cli('/cloud sol', 'no'))
        self.assertFalse(self.core.session_policy(self.key)['cloud'])
        self.assertIn('Cloud authorized', self.cli('/cloud sol', 'yes'))
        self.assertTrue(self.core.session_policy(self.key)['cloud'])

    def test_memory_ask_preflight_blocks_before_review(self):
        self.core.personal.add('preferences', self.message, domain='study')
        with self.assertRaisesRegex(Blocked, 'cloud-authorized'):
            self.cli('/memory-ask learning')
        self.core.consent(self.key, True, 'sol', confirmed=True)
        self.core.set_budget(1, 50000)
        self.core.ask(self.key, 'What is ACID?')
        with self.assertRaisesRegex(Blocked, 'budget reached'):
            self.cli('/memory-ask learning')
        self.assertEqual(len(self.adapter.calls), 1)

    def test_reviewed_request_language_contract(self):
        self.core.consent(self.key, True, 'sol', confirmed=True)
        self.core.personal.add('preferences', self.message, domain='study')
        review = self.core.prepare_memory(self.key, 'Plan a learning session.')
        self.assertIn('language of the task field', review.payload)
        self.core.ask_memory(self.key, review, confirmed=True)
        self.assertIn('language of the task field', self.adapter.calls[-1][1])
        self.assertEqual(len(self.adapter.calls), 1)
