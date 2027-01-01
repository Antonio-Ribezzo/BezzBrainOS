"""Synthetic cross-interface acceptance. No network or personal data."""
from contextlib import redirect_stdout
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
import json
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from bezzbrainos.cli import command
from bezzbrainos.ide_bridge import dispatch
from bezzbrainos.providers.model_adapter import Response, MODELS
from bezzbrainos.runtime.core import Core, Blocked
from bezzbrainos.tools.skills import economics
from tests.test_library_bridge import Fake


class UnifiedAssistant(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.fake = Fake()
        self.core = Core(self.root / 'data', self.fake)
        self.key = self.core.new('Acceptance')

    def cli(self, line, approve=True):
        output = StringIO()
        with redirect_stdout(output), patch('bezzbrainos.cli.confirm', return_value=approve):
            command(self.core, self.key, line)
        return output.getvalue()

    def bridge(self, op, **args):
        return dispatch(self.core, dict(op=op, **args))

    def apply(self, action):
        preview = self.bridge('planner_preview', command=action)
        return self.bridge('planner_apply', command=action, snapshot=preview['snapshot'], confirmed=True)

    def test_terminal_to_ide_to_terminal(self):
        path = self.root / 'sample.md'
        path.write_text('# Lesson\nInventory costs vary with production volumes.', encoding='utf-8')
        self.cli('/document-import ' + str(path))
        key = self.core.knowledge.list()[0]['id']
        opts = dict(question='Inventory', document_id=key, category=None)
        drill = self.bridge('local_skill', skill='drill', **opts)['report']
        self.assertIn('____', drill)
        self.assertIn('Answer key', drill)
        self.assertIn('production', drill)
        self.cli('/planner plan study today Inventory exam')
        self.core = Core(self.root / 'data', self.fake)
        rows = self.bridge('planner_items')['items']
        self.assertEqual(len(rows), 5)
        task = next(r for r in rows if r['kind'] == 'task')
        self.apply('done ' + task['id'])
        self.assertIn('1/4 tasks done', self.cli('/planner goals'))
        self.assertFalse(self.fake.calls)
        self.assertFalse(self.core.memory.history(self.key))
        self.core.consent(self.key, True, 'sol', confirmed=True)
        args = dict(session=self.key, skill='quiz', **opts)
        with self.assertRaises(ValueError):
            self.bridge('knowledge_prepare', **args)
        self.cli(f'/document-meta {key} personal Cost accounting')
        review = self.bridge('knowledge_prepare', **args)
        self.assertIn('answer key', review['payload'])
        self.assertIn('Inventory', self.cli('/sources --category "Cost accounting" Inventory'))
        self.assertFalse(self.fake.calls)
        self.bridge('knowledge_send', **args, snapshot=review['snapshot'], confirmed=True)
        self.assertEqual(self.fake.calls[0][0], MODELS['luna'])
        self.assertNotIn('Inventory exam', self.fake.calls[0][1])
        self.assertEqual(self.core.memory.sources(self.key)[0]['doc_id'], key)
        self.assertEqual(self.core.memory.history(self.key)[0]['cloud_context'], 'none')
        self.core.ask(self.key, 'What is ACID?')
        self.assertNotIn('production volumes', self.fake.calls[-1][1])
        self.assertEqual(self.core.budget()['calls_started'], 2)

    def test_comparison_requires_distinct_eligible_sources(self):
        self.core.consent(self.key, True, confirmed=True)
        self.core.knowledge.add('First', 'Inventory is expensive. ' * 200, visibility='personal')
        second = self.core.knowledge.add('Second', 'Inventory cost is low.')
        self.assertIn('Second', self.cli('/sources Inventory'))
        with self.assertRaisesRegex(ValueError, 'at least two'):
            self.cli('/skill compare Inventory')
        self.core.document_metadata(second, 'study', 'public')
        review = self.core.prepare_knowledge(self.key, 'Inventory', skill='compare')
        self.assertEqual(len({r['doc_id'] for r in json.loads(review.fingerprint)}), 2)
        self.core.document_metadata(second, 'study', 'restricted')
        with self.assertRaises(ValueError):
            self.core.ask_knowledge(self.key, review, confirmed=True)
        self.assertFalse(self.fake.calls)

    def test_skill_change_cancel_and_budget(self):
        self.core.knowledge.add('Notes', 'Customers need shorter onboarding.', visibility='public')
        self.core.consent(self.key, True, 'sol', confirmed=True)
        self.cli('/skill interview onboarding', False)
        args = dict(session=self.key, question='onboarding', document_id=None, category=None)
        review = self.bridge('knowledge_prepare', skill='venture', **args)
        with self.assertRaises(ValueError):
            self.bridge('knowledge_send', skill='brief', **args, snapshot=review['snapshot'], confirmed=True)
        self.assertFalse(self.fake.calls)
        self.core.set_budget(1, 200000)
        self.core.ask(self.key, 'Explain ACID.')
        with self.assertRaises(Blocked):
            self.bridge('knowledge_send', skill='venture', **args, snapshot=review['snapshot'], confirmed=True)
        self.assertEqual(len(self.fake.calls), 1)

    def test_unknown_labels_flagged_and_local_command_not_sent(self):
        self.core.knowledge.add('Lesson', 'Inventory costs vary.', visibility='public')
        self.core.consent(self.key, True, confirmed=True)
        with self.assertRaises(Blocked):
            self.core.ask(self.key, '/planner goal - Personal item')
        self.assertFalse(self.fake.calls)
        self.core.adapter = lambda model, prompt: Response('BEZZ_ANSWER_V1 See [K9].', None)
        self.assertIn('Source check warning', self.cli('/skill cards Inventory'))

    def test_plan_cancel_stale_and_replay(self):
        self.cli('/planner goal today First', False)
        self.assertFalse(self.core.planner.items())
        action = 'plan launch today Pilot'
        token = self.bridge('planner_preview', command=action)['snapshot']
        for confirmed in (False, 1, 'yes'):
            with self.assertRaises(ValueError):
                self.bridge('planner_apply', command=action, snapshot=token, confirmed=confirmed)
        self.apply('task - - Another item')
        with self.assertRaises(ValueError):
            self.bridge('planner_apply', command=action, snapshot=token, confirmed=True)
        self.assertEqual(len(self.core.planner.items()), 1)
        self.assertNotIn('Another item', self.cli('/planner today'))

    def test_planner_preview_expires_after_inverse_change_and_across_stores(self):
        action = 'goal - Accounting exam'
        preview = self.core.planner.run(action)
        other = Core(self.root / 'other', self.fake)
        with self.assertRaisesRegex(ValueError, 'Plan changed'):
            other.planner.run(action, snapshot=preview['snapshot'], confirmed=True)
        self.core = Core(self.root / 'data', self.fake)
        self.core.planner.run(action, snapshot=preview['snapshot'], confirmed=True)
        self.apply('remove ' + self.core.planner.items()[0]['id'])
        with self.assertRaisesRegex(ValueError, 'Plan changed'):
            self.core.planner.run(action, snapshot=preview['snapshot'], confirmed=True)
        self.assertEqual(self.core.planner.items(), [])

    def test_terminal_commands_stay_out_of_ordinary_ide_chat(self):
        self.core.consent(self.key, True, confirmed=True)
        for text in ('/search operating costs', '  /FORGET abc123', '/quota saver', '/typo sample'):
            with self.subTest(text=text), self.assertRaises(Blocked):
                self.bridge('ask', session=self.key, question=text, share_current=False, confirmed=False)
        self.assertEqual(self.fake.calls, [])
        self.assertEqual(self.core.memory.history(self.key), [])

    def test_drill_follows_fts_for_accents_and_short_terms(self):
        self.core.knowledge.add('Appunti', 'La velocità aumenta durante la discesa. AI systems support classification.')
        for topic, original in [('velocita', 'velocità'), ('AI', 'classification')]:
            report = self.cli('/drill ' + topic)
            self.assertIn('____', report)
            self.assertIn(original, report)
        self.assertFalse(self.fake.calls)

    def test_template_rollback(self):
        with self.core.memory.connect() as db:
            db.execute("""CREATE TRIGGER reject_step BEFORE INSERT ON bezz_plan WHEN NEW.kind='task'
                          BEGIN SELECT RAISE(ABORT,'synthetic failure'); END""")
        action = 'plan research today Market'
        token = self.core.planner.run(action)['snapshot']
        with self.assertRaises(sqlite3.IntegrityError):
            self.core.planner.run(action, snapshot=token, confirmed=True)
        self.assertEqual(token, self.core.planner.run(action)['snapshot'])
        self.assertFalse(self.core.planner.items())

    def test_goal_lifecycle_and_recurring_catch_up(self):
        self.apply('goal - Learn')
        goal = self.core.planner.items()[0]['id']
        old = date.today() - timedelta(days=15)
        self.apply(f'task {goal} {old} Recall')
        key = next(r['id'] for r in self.core.planner.items() if r['parent'])
        self.assertIn('overdue', self.cli('/planner today'))
        self.apply(f'repeat {key} 7')
        self.apply('done ' + key)
        task = next(r for r in self.core.planner.items() if r['id'] == key)
        self.assertEqual((task['due'], task['cycles'], task['done']), ((old + timedelta(days=21)).isoformat(), 1, 0))
        for action in ('done ' + goal, 'remove ' + goal, 'move ' + key + ' -'):
            with self.assertRaises(ValueError):
                self.apply(action)
        self.apply(f'repeat {key} 0')
        self.apply('done ' + key)
        self.apply('done ' + goal)
        with self.assertRaises(ValueError):
            self.apply('reopen ' + key)
        for action in ('reopen ' + goal, 'reopen ' + key, f'move {key} today', f'rename {key} New title'):
            self.apply(action)
        self.assertIn('New title', self.cli('/planner tasks ' + goal))
        self.apply('remove ' + key)
        self.apply('remove ' + goal)
        self.assertFalse(self.core.planner.items())

    def test_invalid_plans(self):
        for action in ('goal 2026-02-29 Bad date', 'task unknown today Bad parent', 'plan launch - No date',
                       'plan study 9999-12-31 Overflow', 'agenda 366', 'task - today x\nremove y', 'shell anything'):
            with self.subTest(action=action), self.assertRaises(ValueError):
                self.core.planner.run(action)
        self.assertFalse(self.core.planner.items())

    def test_break_even(self):
        self.assertIn('units) = 4', economics('1 0,40 0.10'))
        self.assertIn('Operating result = 200.00', self.cli('/economics 1000 25 15 120'))
        self.assertIn('No break-even', economics('10 5 5'))
        self.assertIn('Operating result = -3.00', economics('0 4 5 3'))
        for bad in ('1 0.123 0', 'NaN 2 3', '3 1 -1', '1 2 3 4.5'):
            with self.assertRaises(ValueError):
                economics(bad)
        self.assertFalse(self.fake.calls)

    def test_direct_agent_matches_single_step_transport(self):
        from bezzbrainos.cli import ROOT
        from bezzbrainos.providers.model_adapter import OpenCodeAdapter
        from bezzbrainos.providers.luna_transport import CloudProtocolError, parse_events
        workspace = ROOT / 'cloud-workspace'
        agent = (workspace / '.opencode/agents/direct-answer.md').read_text(encoding='utf-8')
        self.assertIn('steps: 1', agent.split('---')[1].splitlines())
        with patch('bezzbrainos.providers.model_adapter.find_executable', return_value=Path('opencode.exe')):
            OpenCodeAdapter(workspace).check()
        def step(mid):
            return [json.dumps(dict(type=kind, sessionID='ses_fake', part=dict(messageID=mid, **part)))
                    for kind, part in [('step_start', {}), ('text', {'text': 'ok'}), ('step_finish', {'reason': 'stop'})]]
        self.assertEqual(parse_events('\n'.join(step('m1')))[0], 'ok')
        with self.assertRaises(CloudProtocolError):
            parse_events('\n'.join(step('m1') + step('m2')))

    def test_non_boolean_consent_rejected(self):
        with self.assertRaises(Blocked):
            self.core.consent(self.key, True, confirmed='yes')
        self.core.consent(self.key, True, confirmed=True)
        with self.assertRaises(Blocked):
            self.core.public_boundary(self.key, confirmed=1)
        with self.assertRaises(Blocked):
            self.core.ask(self.key, 'Explain ACID.', share_current=True, confirmed='false')
        self.assertFalse(self.fake.calls)
