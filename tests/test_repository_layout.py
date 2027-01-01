"""Regression checks for the package migration; never invoke a provider."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from bezzbrainos.cli import ROOT, LEGACY


class RepositoryLayoutTests(unittest.TestCase):
    def test_paths_still_point_to_checkout_root(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(ROOT, root)
        self.assertEqual(LEGACY, root.parent / 'PersonalAIOS' / 'router-v02' / 'data')
        self.assertTrue((ROOT / 'cloud-workspace' / 'opencode.json').is_file())

    def test_original_brand_assets_preserved(self):
        expected = {
            'BEZZ-favicon.webp': '9f50a321006fe0968295db33e48609ee93b5d5b43675847d969e8a554d1a685e',
            'logo-animation.webp': 'c34adf7ea6415b528055c8e12abc0aeece4f8e08869a2d5ce49e5dba3ae3bd1c',
            'sfondo.webp': 'b3b5ec333d03a3dcd085d222ae27d4f96b45b1b495eb05da86fd9b277882d9c7',
        }
        for name, digest in expected.items():
            with self.subTest(name=name):
                self.assertEqual(hashlib.sha256((ROOT / 'assets' / 'brand' / name).read_bytes()).hexdigest(), digest)
        self.assertEqual((ROOT / 'assets' / 'brand' / 'BEZZ.ico').read_bytes()[:4], b'\x00\x00\x01\x00')

    def run_python(self, *args, cwd=ROOT):
        return subprocess.run([sys.executable, '-B', *map(str, args)], cwd=cwd,
                              capture_output=True, text=True, timeout=30)

    def test_both_entrypoints_preserve_error_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'not-created'
            for entry in [(ROOT / 'bezz.py',), ('-m', 'bezzbrainos')]:
                with self.subTest(entry=entry):
                    result = self.run_python(*entry, '--status', '--data', data)
                    self.assertEqual(result.returncode, 2, result.stderr)
                    self.assertIn('No data store', result.stdout)
                    self.assertFalse(data.exists())

    def test_script_from_other_directory_and_module_share_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'data'
            init = self.run_python(ROOT / 'bezz.py', '--init', '--data', data, cwd=tmp)
            self.assertEqual(init.returncode, 0, init.stdout + init.stderr)
            self.assertTrue((data / 'conversations.sqlite3').is_file())
            status = self.run_python('-m', 'bezzbrainos', '--status', '--data', data)
            self.assertEqual(status.returncode, 0, status.stdout + status.stderr)
            self.assertIn('v' + (ROOT / 'VERSION').read_text().strip(), status.stdout)
            # Both entry points use the same persistent session ID.
            self.assertEqual(next(x for x in init.stdout.splitlines() if x.startswith('Session:')),
                             next(x for x in status.stdout.splitlines() if x.startswith('Session:')))

    def test_legacy_and_module_benchmark_identical(self):
        old = self.run_python('benchmark_context.py')
        new = self.run_python('-m', 'benchmarks.context')
        self.assertEqual(old.returncode, 0, old.stderr)
        self.assertEqual(new.returncode, 0, new.stderr)
        self.assertEqual(old.stdout, new.stdout)
        self.assertEqual(len(new.stdout.splitlines()), 4)
