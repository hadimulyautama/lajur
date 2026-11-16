"""Offline startup gate check: no hosted connection or service is started."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class HostedBlockerTest(unittest.TestCase):
    def test_empty_config_is_refused_without_importing_runtime(self):
        env = {'PATH': '/usr/bin:/bin', 'PYTHONDONTWRITEBYTECODE': '1'}
        result = subprocess.run([sys.executable, str(ROOT / 'scripts/hosted_blocker_nov16.py')],
                                env=env, cwd=ROOT, capture_output=True, text=True, timeout=5, check=False)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, '')
        self.assertEqual(result.stderr.strip(), 'Lajur hosted startup is disabled: hosted database, security, storage and recovery gates remain open.')
        self.assertNotIn('DJANGO', result.stderr)
