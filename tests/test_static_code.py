import tempfile
import unittest
from pathlib import Path

from bezzbrainos.tools.static_code import answer_static_code_question


SOURCES = (
    ('main.py', '''from pricing import calculate_total

def main():
    subtotal = 120.0
    discount = 0.10
    total = calculate_total(subtotal, discount)
    print(f"Total: {total:.2f}")

if __name__ == "__main__":
    main()
'''),
    ('pricing.py', '''def calculate_total(amount, discount_rate):
    if amount < 0:
        raise ValueError("Amount cannot be negative")
    if not 0 <= discount_rate <= 1:
        raise ValueError("Invalid discount rate")
    return amount * (1 - discount_rate)
'''),
    ('test_pricing.py', '''import unittest
from pricing import calculate_total

class PricingTests(unittest.TestCase):
    def test_discount(self):
        self.assertEqual(calculate_total(100, 0.10), 90)
    def test_negative_amount(self):
        with self.assertRaises(ValueError):
            calculate_total(-10, 0.10)
'''),
)

QUESTION = (
    "Inspect the active code workspace and identify: 1. The application entry point. "
    "2. The calculate_total function and its validation rules. "
    "3. The expected application output. Reference the source files. "
    "Do not execute commands or modify files. Keep the answer under 100 words."
)


class StaticCodeTests(unittest.TestCase):
    def test_entry_validation_and_output_are_answered_deterministically(self):
        answer = answer_static_code_question(QUESTION, SOURCES)
        self.assertIsNotNone(answer)
        self.assertIn('main.py:9-10', answer)
        self.assertIn('main.py:3-7', answer)
        self.assertIn('pricing.py:1-6', answer)
        self.assertIn('amount < 0', answer)
        self.assertIn('not 0 <= discount_rate <= 1', answer)
        self.assertIn('Total: 108.00', answer)
        self.assertIn('project code not executed', answer)
        self.assertLess(len(answer.split()), 100)

    def test_semantic_architecture_question_falls_back_to_code_analyst(self):
        self.assertIsNone(answer_static_code_question('Analyze the architecture of my project.', SOURCES))

    def test_incomplete_output_program_falls_back(self):
        sources = (
            ('main.py', 'def main():\n    print(load_from_network())\nif __name__ == "__main__":\n    main()\n'),
        )
        self.assertIsNone(answer_static_code_question('What is the expected output of my project?', sources))

    def test_arbitrary_calls_are_never_executed(self):
        with tempfile.TemporaryDirectory() as temp:
            marker = Path(temp) / 'must-not-exist.txt'
            source = (f"def main():\n    open({str(marker)!r}, 'w').write('bad')\n"
                      "if __name__ == '__main__':\n    main()\n")
            result = answer_static_code_question('What is the expected output of my project?', (('main.py', source),))
            self.assertIsNone(result)
            self.assertFalse(marker.exists())

    def test_imported_module_side_effect_prevents_output_prediction(self):
        sources = (
            SOURCES[0],
            ('pricing.py', 'print("module side effect")\n' + SOURCES[1][1]),
        )
        self.assertIsNone(answer_static_code_question('What is the expected output of my project?', sources))

    def test_external_import_prevents_output_prediction(self):
        main = SOURCES[0][1].replace('from pricing import calculate_total',
                                     'import os\nfrom pricing import calculate_total')
        self.assertIsNone(answer_static_code_question(
            'What is the expected output of my project?', (('main.py', main), SOURCES[1])))

    def test_entry_guard_before_function_definition_prevents_prediction(self):
        main = ('if __name__ == "__main__":\n    main()\n\n'
                'def main():\n    print("late")\n')
        self.assertIsNone(answer_static_code_question(
            'What is the expected output of my project?', (('main.py', main),)))

    def test_ambiguous_entry_points_fall_back(self):
        sources = SOURCES + (('other.py', 'def run():\n    print("other")\nif __name__ == "__main__":\n    run()\n'),)
        self.assertIsNone(answer_static_code_question(QUESTION, sources))

    def test_incomplete_source_index_falls_back(self):
        self.assertIsNone(answer_static_code_question(QUESTION, SOURCES, source_index_complete=False))

    def test_syntax_error_file_is_ignored_and_incomplete_query_falls_back(self):
        self.assertIsNone(answer_static_code_question(QUESTION, (('broken.py', 'def x(:\n'),)))

    def test_inventory_query_lists_top_level_functions_and_imports(self):
        answer = answer_static_code_question('List the functions and imports in the active workspace.', SOURCES)
        self.assertIsNotNone(answer)
        self.assertIn('calculate_total()', answer)
        self.assertIn('main()', answer)
        self.assertIn('unittest', answer)
        self.assertIn('main.py', answer)
        self.assertIn('pricing.py', answer)

    def test_else_branch_validation_is_reported_with_negated_condition(self):
        sources = (('rules.py', 'def check_value(value):\n    if value >= 0:\n        pass\n    else:\n        raise ValueError("negative")\n'),)
        answer = answer_static_code_question('Show check_value validation rules in my workspace.', sources)
        self.assertIsNotNone(answer)
        self.assertIn('not (value >= 0)', answer)
        self.assertIn('ValueError', answer)

    def test_inventory_respects_explicit_file_reference(self):
        answer = answer_static_code_question('List the functions in main.py in my workspace.', SOURCES)
        self.assertIsNotNone(answer)
        self.assertIn('main()', answer)
        self.assertNotIn('calculate_total()', answer)

    def test_source_reference_phrase_does_not_trigger_inventory(self):
        answer = answer_static_code_question(QUESTION, SOURCES)
        self.assertNotIn('Imports:', answer)
        self.assertNotIn('Classes:', answer)


if __name__ == '__main__':
    unittest.main()
