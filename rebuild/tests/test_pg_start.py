"""Static gates for the dedicated runtime. Integration needs disposable PG."""
import pathlib
import subprocess
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / 'pg-start.sh'


class DatabaseStartTest(unittest.TestCase):
    def test_shell_syntax(self):
        subprocess.run(['sh', '-n', str(SCRIPT)], check=True, timeout=5)

    def test_runtime_restricts_install_and_tcp(self):
        source = SCRIPT.read_text()
        for required in ('RAILWAY_SERVICE_ID', 'RAILWAY_VOLUME_MOUNT_PATH',
                         'install-synthetic', 'listen_addresses=', 'ssl=on',
                         'hostnossl all all ::/0 reject',
                         'hostssl lajur_beta_pilot lajur_pilot_identity ::/0 scram-sha-256',
                         'hostssl lajur_beta_pilot lajur_pilot_a ::/0 scram-sha-256',
                         'hostssl lajur_beta_pilot lajur_pilot_b ::/0 scram-sha-256',
                         'host all all ::/0 reject', '-verify_hostname', 'subjectAltName'):
            self.assertIn(required, source)
        self.assertNotIn('initdb', source)
        self.assertNotIn('DROP DATABASE', source)
        self.assertNotIn('set -x', source)

    def test_unknown_scope_stops_before_postgres(self):
        result = subprocess.run(['sh', str(SCRIPT)], env={'PATH':'/usr/bin:/bin'},
                                capture_output=True, text=True, timeout=5)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stderr.strip(), 'Lajur database startup held')
