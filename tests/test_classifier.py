import unittest
from bezzbrainos.runtime.classifier import classify

class RoutingTests(unittest.TestCase):
    def test_default_local(self):
        self.assertEqual(classify('Explain a primary key.').target, 'local')
    def test_complex(self):
        self.assertEqual(classify('Design a distributed financial transaction architecture.').target, 'cloud')
    def test_local_override(self):
        self.assertEqual(classify('Design a distributed system.', 'local', urgent=True).target, 'local')
    def test_cloud_explicit(self):
        self.assertEqual(classify('Explain ACID.', 'cloud').target, 'cloud')
    def test_private_overrides_cloud(self):
        self.assertEqual(classify('Design an architecture.', 'cloud', private=True).target, 'local')
    def test_sensitive_heuristic(self):
        self.assertEqual(classify('Review confidential architecture.', 'cloud').target, 'local')
    def test_urgent(self):
        self.assertEqual(classify('Explain ACID.', urgent=True).target, 'cloud')
    def test_urgent_text(self):
        self.assertEqual(classify('Urgent: explain ACID.').target, 'cloud')
    def test_long_prompt(self):
        self.assertEqual(classify('x' * 4001).target, 'cloud')
    def test_empty(self):
        with self.assertRaises(ValueError):
            classify('  ')
    def test_unknown_mode(self):
        with self.assertRaises(ValueError):
            classify('hello', 'invalid')

if __name__ == '__main__':
    unittest.main()
