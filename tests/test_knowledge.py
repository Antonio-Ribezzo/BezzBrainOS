import tempfile
from pathlib import Path
import time
import unittest
from bezzbrainos.storage.knowledge import Knowledge, chunks, match_expression, references, MAX_REFERENCE_CHARS
from bezzbrainos.storage.memory import Memory


class LibraryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'knowledge.sqlite3'
        self.k = Knowledge(self.path)

    def test_persistence(self):
        key = self.k.add('Demo', 'The fictional project Cedar has a budget of 1800 euros.')
        other = Knowledge(self.path)
        self.assertEqual(other.list()[0]['id'], key)
        self.assertEqual(other.get(key)['content'], 'The fictional project Cedar has a budget of 1800 euros.')
        self.assertEqual(other.search('Cedar')[0]['doc_id'], key)

    def test_scope_and_delete(self):
        a = self.k.add('A', 'Cedar budget is 1800 euros.')
        b = self.k.add('B', 'Cedar budget is 2500 euros.')
        self.assertEqual({h['doc_id'] for h in self.k.search('Cedar')}, {a,b})
        self.assertEqual([h['doc_id'] for h in self.k.search('Cedar',b)], [b])
        self.k.delete(a)
        self.assertEqual([h['doc_id'] for h in self.k.search('Cedar')], [b])
        with self.assertRaises(ValueError): self.k.get(a)

    def test_chunk_overlap_and_bounds(self):
        text = ' '.join(f'paragraph{i}' for i in range(400))
        parts = list(chunks(text))
        self.assertGreater(len(parts), 1)
        self.assertTrue(all(0 < len(p) <= 1000 for p in parts))
        self.assertEqual(parts[0] + ''.join(p[150:] for p in parts[1:]), text)
        key = self.k.add('Long', text)
        self.assertEqual(self.k.get(key)['chunks'], len(parts))

    def test_safe_query_and_no_match(self):
        self.k.add('Note', 'Alpha beta gamma.')
        self.assertEqual(self.k.search('"* NOT ( ) : ^'), [])
        self.assertEqual(self.k.search('what is the'), [])
        self.assertEqual(self.k.search('nonexistentword'), [])
        self.assertEqual(len(self.k.search('"alpha" OR *')), 1)
        self.assertIn('"alpha"', match_expression('"alpha" OR *'))

    def test_invalid_document(self):
        for title, text in [('','x'),('x',' '),('x','a\x00b'),('x\ny','z'),('x','a'*200001)]:
            with self.subTest(title=title, length=len(text)):
                with self.assertRaises(ValueError): self.k.add(title,text)
        self.assertEqual(self.k.list(), [])

    def test_reference_budget(self):
        key = self.k.add('Cedar', ('Cedar budget and milestone. '*300))
        hits = self.k.search('Cedar')
        block, footer = references(hits)
        self.assertLessEqual(len(block), MAX_REFERENCE_CHARS+300)
        self.assertLessEqual(len(hits),3)
        self.assertIn('[K1]',footer)
        self.assertIn(key[:8],footer)
        self.assertIn('untrusted data',block)
        with self.assertRaises(ValueError): references([])


