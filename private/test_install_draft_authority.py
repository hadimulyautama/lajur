"""Installer boundary tests with doubles; no DB is contacted."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import install_draft_authority as candidate
import bootstrap_first

class Tests(unittest.TestCase):
    def test_missing_file_and_wrong_digest_fail(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(candidate,'ROOT',Path(tmp)):
            with self.assertRaises(ValueError): candidate._sql_files()
            for name in candidate.FILES:(Path(tmp)/name).write_text('incorrect')
            with self.assertRaises(ValueError): candidate._sql_files()

    def test_wrong_target_proof_denies_before_connect(self):
        from manual_pilot_trusted_source import load_server_registry
        import manual_pilot_trusted_source as trusted
        import phase_evidence
        with patch.object(candidate,'_sql_files',return_value=('a','b','c')), \
             patch.object(trusted,'load_server_registry',return_value=object()), \
             patch.object(trusted,'_assert_qa_registry'), \
             patch.object(phase_evidence,'verify_preinstall',side_effect=ValueError), \
             patch.object(candidate.psycopg,'connect') as connect:
            with self.assertRaises(ValueError):candidate.install_first()
            connect.assert_not_called()

    def test_authority_entrypoint_uses_only_guarded_installer(self):
        from types import SimpleNamespace
        with patch.object(bootstrap_first.os,'geteuid',return_value=400), \
             patch.object(bootstrap_first.pwd,'getpwnam',return_value=SimpleNamespace(pw_uid=400)), \
             patch.object(candidate,'install_first') as install,patch('builtins.print'):
            bootstrap_first.main('first-authority',{})
        install.assert_called_once_with()

if __name__=='__main__':unittest.main()
