"""Static fixture-scope checks; not evidence that PostgreSQL ran."""
import ast
from pathlib import Path
import subprocess
import unittest
ROOT=Path(__file__).resolve().parent
class TestDedicatedSmoke(unittest.TestCase):
    def test_shell_uses_exact_disposable_cluster_and_no_tcp(self):
        source=(ROOT/'db-dedicated-smoke.sh').read_text()
        for fragment in ("[ ! -e /var/lib/postgresql/18/docker ]","[ ! -e /run/lajur-release ]","listen_addresses=''","unix_socket_directories=/var/run/postgresql","gosu postgres initdb"):
            self.assertIn(fragment,source)
        subprocess.run(['/bin/sh','-n',str(ROOT/'db-dedicated-smoke.sh')],check=True)
    def test_runs_each_phase_and_negative_checks(self):
        source=(ROOT/'db-dedicated-smoke.sh').read_text()
        for text in ('worker allocate wrong','worker allocate valid','worker migrate wrong','worker migrate valid','worker authority valid','worker seed badseed','worker seed valid',"[ \"$(state)\" = '1|8' ]"):
            self.assertIn(text,source)
        self.assertLess(source.index('worker allocate wrong'),source.index('worker allocate valid'))
        self.assertLess(source.index('worker seed badseed'),source.index('worker seed valid'))
    def test_worker_calls_real_entrypoint_without_test_patching(self):
        code=ast.parse((ROOT/'fixture_dedicated_worker.py').read_text())
        calls=[node for node in ast.walk(code) if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and isinstance(node.func.value,ast.Name) and node.func.value.id=='dedicated_disposable_entrypoint' and node.func.attr=='run']
        self.assertEqual(len(calls),1)
        self.assertNotIn('unittest.mock',(ROOT/'fixture_dedicated_worker.py').read_text())
    def test_prepare_writes_no_private_key_to_anchor(self):
        source=(ROOT/'fixture_dedicated_prepare.py').read_text()
        self.assertNotIn('private.pem',source)
        for name in ('release.json','receipt.json','receipt.sig','signer.pem'):
            self.assertIn(name,source)
if __name__=='__main__':unittest.main()
