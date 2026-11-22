"""Offline checks for the isolated PostgreSQL TLS build fixture."""
import unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
class PolicyTests(unittest.TestCase):
    def test_rules_are_ordered_narrow_and_deny_by_default(self):
        rules=[line.split() for line in (HERE/'fixture-hba.conf').read_text().splitlines() if line and not line.startswith('#')]
        self.assertEqual(rules[0],['local','all','all','trust'])
        self.assertEqual(rules[1],['hostnossl','all','all','::1/128','reject'])
        self.assertEqual(rules[2:5],[['hostssl','lajur_draft_fixture',role,'::1/128','scram-sha-256'] for role in ('lajur_fixture_runtime','lajur_fixture_a','lajur_fixture_b')])
        self.assertEqual(rules[5:],[['host','all','all','::1/128','reject'],['host','all','all','127.0.0.1/32','reject']])
    def test_fixture_contains_all_network_oracles(self):
        script=(HERE/'test-private-tls.sh').read_text()
        for fragment in ('listen_addresses=::1','sslmode=verify-full','hostaddr=::1','sslmode=disable',
                         'user=lajur_fixture_admin','user=lajur_fixture_migrator','wronghost','wrongca','ssl_min_protocol_version=TLSv1.2'):
            self.assertIn(fragment,script)
        self.assertNotIn('/var/lib/postgresql/lajur-tls',script)
        self.assertNotIn('0.0.0.0',script)
    def test_build_image_never_runs_service(self):
        docker=(HERE/'Dockerfile').read_text()
        self.assertIn('18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86',docker)
        self.assertIn('ENTRYPOINT ["/bin/true"]',docker)
        self.assertIn('USER 65532:65532',docker)
        self.assertNotIn('EXPOSE ',docker)
if __name__=='__main__':unittest.main()
