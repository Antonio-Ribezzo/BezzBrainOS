"""Synthetic binary fixtures: never execute these files or invoke a provider."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from bezzbrainos.providers.executor import _native, find_executable


class PlatformDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def binary(self, name, magic):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(magic + b'\x00' * 32)
        p.chmod(0o700)
        return p

    def test_windows_pe_only(self):
        self.assertTrue(_native(self.binary('opencode.exe', b'MZ'), 'win32'))
        self.assertFalse(_native(self.binary('opencode.cmd', b'MZ'), 'win32'))
        self.assertFalse(_native(self.binary('bad.exe', b'#!'), 'win32'))

    def test_linux_elf_only(self):
        p = self.binary('opencode', b'\x7fELF')
        self.assertTrue(_native(p, 'linux'))
        self.assertFalse(_native(p, 'darwin'))

    def test_macos_thin_and_universal(self):
        for magic in (b'\xcf\xfa\xed\xfe', b'\xfe\xed\xfa\xce', b'\xca\xfe\xba\xbe', b'\xbf\xba\xfe\xca'):
            self.assertTrue(_native(self.binary('opencode', magic), 'darwin'))

    def test_scripts_rejected(self):
        p = self.binary('opencode', b'#!/bin/sh\n')
        self.assertFalse(_native(p, 'linux'))
        self.assertFalse(_native(p, 'darwin'))

    @unittest.skipIf(os.name == 'nt', 'POSIX execute permission test')
    def test_nonexecutable_rejected(self):
        p = self.binary('opencode', b'\x7fELF')
        p.chmod(0o600)
        self.assertFalse(_native(p, 'linux'))

    def test_explicit_native_path(self):
        for platform, name, magic in [('win32', 'opencode.exe', b'MZ'), ('linux', 'opencode', b'\x7fELF'), ('darwin', 'opencode', b'\xcf\xfa\xed\xfe')]:
            with self.subTest(platform=platform), patch('bezzbrainos.providers.executor.sys.platform', platform):
                p = self.binary(name, magic)
                self.assertEqual(find_executable(str(p)), p.resolve())

    def test_explicit_bad_does_not_fallback(self):
        p = self.binary('opencode', b'#!')
        with patch('bezzbrainos.providers.executor.sys.platform','linux'), patch('bezzbrainos.providers.executor.shutil.which') as which:
            with self.assertRaises(FileNotFoundError):
                find_executable(str(p))
            which.assert_not_called()

    def test_path_discovery(self):
        p = self.binary('opencode', b'\x7fELF')
        with patch('bezzbrainos.providers.executor.sys.platform','linux'), patch('bezzbrainos.providers.executor.shutil.which', return_value=str(p)), patch('bezzbrainos.providers.executor.Path.home', return_value=self.root):
            self.assertEqual(find_executable(), p.resolve())

    def test_posix_npm_wrapper_locates_binary_not_script(self):
        shim = self.binary('bin/opencode', b'#!/bin/sh\n')
        native = self.binary('lib/node_modules/@opencode/cli/bin/opencode', b'\x7fELF')
        with patch('bezzbrainos.providers.executor.sys.platform','linux'), patch('bezzbrainos.providers.executor.shutil.which',return_value=str(shim)), patch('bezzbrainos.providers.executor.Path.home',return_value=self.root):
            self.assertEqual(find_executable(), native.resolve())

    def test_posix_default_install(self):
        p = self.binary('.opencode/bin/opencode', b'\xcf\xfa\xed\xfe')
        with patch('bezzbrainos.providers.executor.sys.platform','darwin'), patch('bezzbrainos.providers.executor.shutil.which',return_value=None), patch('bezzbrainos.providers.executor.Path.home',return_value=self.root):
            self.assertEqual(find_executable(), p.resolve())

    def test_missing_native_binary(self):
        with patch('bezzbrainos.providers.executor.sys.platform','linux'), patch('bezzbrainos.providers.executor.shutil.which',return_value=None), patch('bezzbrainos.providers.executor.Path.home',return_value=self.root):
            with self.assertRaises(FileNotFoundError):
                find_executable()


@unittest.skipIf(os.name == 'nt', 'POSIX launcher smoke tests')
class PosixLauncherTests(unittest.TestCase):
    def test_launcher_from_other_directory_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/'folder with spaces'
            root.mkdir()
            shutil.copyfile(Path(__file__).resolve().parents[1]/'bezz', root/'bezz')
            (root/'bezz').chmod(0o700)
            (root/'bezz.py').write_text('import sys; print(repr(sys.argv[1:]))', encoding='utf-8')
            link = Path(tmp)/'launch'
            link.symlink_to(root/'bezz')
            result = subprocess.run([str(link), '--data','a b','--status'], cwd=tmp, env={**os.environ,'PYTHON':sys.executable}, capture_output=True,text=True,check=True,timeout=10)
            self.assertIn("['--data', 'a b', '--status']", result.stdout)

    def test_existing_venv_preferred(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            shutil.copyfile(Path(__file__).resolve().parents[1]/'bezz',root/'bezz')
            (root/'bezz.py').write_text('print("ready")',encoding='utf-8')
            (root/'.venv/bin').mkdir(parents=True)
            (root/'.venv/bin/python').symlink_to(sys.executable)
            result=subprocess.run(['sh',str(root/'bezz')],env={**os.environ,'PYTHON':'not-a-real-python'},capture_output=True,text=True,check=True,timeout=10)
            self.assertEqual(result.stdout.strip(),'ready')
