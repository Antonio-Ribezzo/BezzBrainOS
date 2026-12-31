import json
from datetime import date
from decimal import localcontext, ROUND_DOWN
from pathlib import Path
import tempfile
import time
import unittest
from bezzbrainos.tools.execution_engine import parse_request, numeric_answer
from bezzbrainos.storage.memory import Memory
from bezzbrainos.storage.personal_memory import PersonalMemory
from bezzbrainos.storage.usage_ledger import UsageLedger
from bezzbrainos.tools.static_code import answer_static_code_question
from tests.test_static_code import SOURCES, QUESTION


class CalculationTests(unittest.TestCase):
    def answer(self, text):
        request = parse_request(text)
        self.assertIsNotNone(request, text)
        return numeric_answer(request, today=date(2026,12,30))

    def test_exact_decimal_arithmetic(self):
        self.assertEqual(self.answer('Calculate 0.1 + 0.2'), '= 0.3')
        self.assertEqual(self.answer('Calcola (12,5 + 2,5) * 4'), '= 60')
        self.assertEqual(self.answer('Calculate 2 + 3 * 4.'), '= 14')

    def test_percentage(self):
        self.assertEqual(self.answer('Calcola 22% di 2580'), '= 567.6')
        self.assertEqual(self.answer('Calculate 12.5% of 80'), '= 10')

    def test_recurring_decimal_is_marked_approximate(self):
        self.assertTrue(self.answer('Calculate 1 / 3').startswith('≈ '))
        self.assertIn('rounded', self.answer('Calculate 1 / 3'))

    def test_decimal_context_isolated_and_rounding_explicit(self):
        with localcontext() as ctx:
            ctx.prec = 3; ctx.rounding = ROUND_DOWN
            self.assertIn('1400.01 EUR', self.answer('Calculate my monthly savings: income 2000.005 EUR, expenses 600 EUR'))
            self.assertEqual(self.answer('Calculate 12345 + 0.01'), '= 12345.01')
            self.assertEqual(ctx.prec, 3)
            self.assertEqual(ctx.rounding, ROUND_DOWN)

    def test_dates_are_explicit_and_signed(self):
        self.assertIn('30 days', self.answer('How many days until 2027-01-29?'))
        self.assertIn('-1 days', self.answer('How many days until 2026-12-29?'))
        self.assertIn('2 giorni', self.answer('Quanti giorni tra 28/02/2028 e 01/03/2028?'))

    def test_invalid_inputs_are_not_executed(self):
        for q in ['Calculate 1 / 0','Calculate 9 ** 99999','Calculate 2 // 1','How many days until 2027-02-30']:
            self.assertIn('Invalid calculation', self.answer(q))
        self.assertIsNone(parse_request('Calculate __import__("os").system("bad")'))

    def test_mixed_and_ambiguous_intent_not_claimed(self):
        for q in ['Calculate 2 + 2 and explain ACID.', 'How many days until my exam?',
                  'List my saved goals and rank them.', 'Calculate my monthly savings.',
                  'Search my documents for "budget" and recommend a plan.', 'Explain output and entry point.']:
            self.assertIsNone(parse_request(q), q)

    def test_mixed_static_question_declines(self):
        for q in ['Analyze the architecture of my project and explain the expected output.',
                  'List the functions in main.py and explain their strengths.',
                  'Identify the active workspace\'s entry point, calculate_total validation rules, and expected output. Also review security.',
                  'What is the expected output of my project? Explain why.']:
            self.assertIsNone(answer_static_code_question(q, SOURCES), q)
        self.assertIn('Total: 108.00', answer_static_code_question(QUESTION,SOURCES))

    def test_static_does_not_resolve_missing_import(self):
        main = SOURCES[0][1].replace('from pricing import calculate_total\n','')
        self.assertIsNone(answer_static_code_question('What is the expected output of my project?',(('main.py',main),SOURCES[1])))

    def test_unsupported_comparison_does_not_guess(self):
        main = 'def main():\n    if 1 in 2:\n        print(1)\n    else:\n        print(2)\nif __name__ == "__main__":\n    main()\n'
        self.assertIsNone(answer_static_code_question('What is the expected output of my project?',(('main.py',main),)))


class LedgerTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.memory=Memory(Path(temp.name)/'test.sqlite3')
        self.ledger=UsageLedger(self.memory)
    def test_unknown_not_zero_and_partial_separate(self):
        self.ledger.begin('a','cloud','gpt','opencode')
        self.ledger.finish('a','completed',1,{'status':'partial','tokens':{'input':3,'output':0}})
        self.ledger.begin('b','cloud','gpt','opencode')
        self.ledger.finish('b','failed',2)
        g=self.ledger.summary()['groups'][0]
        self.assertEqual(g['started'],2);self.assertEqual(g['failed'],1)
        self.assertEqual(g['unknown_usage_runs'],1);self.assertEqual(g['partial_usage_runs'],1)
        self.assertEqual(g['observed_tokens']['output'],0)
        self.assertIsNone(g['observed_tokens']['reasoning'])
        self.assertEqual(g['runs_with_counter']['input'],1)
    def test_interrupted_and_persistence(self):
        self.ledger.begin('a','local','qwen','opencode')
        reopened=UsageLedger(self.memory)
        self.assertEqual(reopened.summary()['groups'][0]['interrupted'],1)
        self.assertEqual(reopened.summary()['groups'][0]['unknown_usage_runs'],1)
    def test_metadata_only_and_time_filter(self):
        self.ledger.begin('a','local','python/execution-engine','python-general')
        self.ledger.finish('a','completed',0.001,{'status':'not_applicable','tokens':{},'prompt':'do not retain'})
        g=self.ledger.summary()['groups'][0]
        self.assertEqual(g['completed'],1);self.assertEqual(g['unknown_usage_runs'],0)
        with self.memory.connect() as db:
            self.assertNotIn('do not retain',str(dict(db.execute('SELECT * FROM execution_usage').fetchone())))
        self.assertEqual(self.ledger.summary(time.time()+60)['groups'],[])


