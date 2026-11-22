"""Offline test of fixed PostgreSQL fixture command selection; no server."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from qa import restore_fixture as restore

class Tests(unittest.TestCase):
    def test_tools_are_fixed_and_sanitized(self):
        with patch.object(restore.subprocess,'run') as run:
            restore.command(['pg_dump','--version'])
        args,kwargs=run.call_args
        self.assertEqual(args[0],['/usr/lib/postgresql/18/bin/pg_dump','--version'])
        self.assertEqual(kwargs['env'],restore.ENV)
        self.assertTrue(restore.ENV['PATH'].startswith('/usr/lib/postgresql/18/bin:'))
        with self.assertRaises(RuntimeError):restore.command(['sh','-c','true'])
    def test_versions_are_checked_before_use(self):
        with patch('pathlib.Path.is_file',return_value=True),patch.object(restore.os,'access',return_value=True), \
             patch.object(restore.subprocess,'run',return_value=SimpleNamespace(stdout='pg_dump (PostgreSQL) 18.7 (Debian)\n')) as run:
            restore.check_binaries()
            self.assertEqual(run.call_count,4)
        with patch('pathlib.Path.is_file',return_value=True),patch.object(restore.os,'access',return_value=True), \
             patch.object(restore.subprocess,'run',return_value=SimpleNamespace(stdout='pg_dump (PostgreSQL) 18.6\n')):
            with self.assertRaises(RuntimeError):restore.check_binaries()

if __name__=='__main__':unittest.main()
