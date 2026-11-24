"""Static fixture-scope checks; not evidence that PostgreSQL ran."""
import ast
from pathlib import Path
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import fixture_dedicated_worker as worker
ROOT=Path(__file__).resolve().parent
class TestDedicatedSmoke(unittest.TestCase):
    def test_shell_uses_exact_disposable_cluster_and_no_tcp(self):
        source=(ROOT/'db-dedicated-smoke.sh').read_text()
        for fragment in ("[ ! -e /var/lib/postgresql/18/docker ]","[ ! -e /run/lajur-release ]","listen_addresses=''","unix_socket_directories=/var/run/postgresql","gosu postgres initdb"):
            self.assertIn(fragment,source)
        subprocess.run(['/bin/sh','-n',str(ROOT/'db-dedicated-smoke.sh')],check=True)
    def test_runs_each_phase_and_negative_checks(self):
        source=(ROOT/'db-dedicated-smoke.sh').read_text()
        for text in ('worker allocate wrong','worker allocate valid','worker provision-credentials badpassword','worker provision-credentials valid','worker check-credentials valid','worker migrate wrong','worker migrate valid','worker authority valid','worker seed badseed','worker seed valid',"[ \"$(state)\" = '1|8' ]"):
            self.assertIn(text,source)
        self.assertLess(source.index('worker allocate wrong'),source.index('worker allocate valid'))
        self.assertLess(source.index('worker seed badseed'),source.index('worker seed valid'))
    def test_worker_calls_real_entrypoint_without_test_patching(self):
        code=ast.parse((ROOT/'fixture_dedicated_worker.py').read_text())
        calls=[node for node in ast.walk(code) if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and isinstance(node.func.value,ast.Name) and node.func.value.id=='subprocess' and node.func.attr=='run']
        self.assertEqual(len(calls),1)
        self.assertEqual(ast.literal_eval(calls[0].args[0].elts[0]),'/usr/local/bin/lajur-dedicated-disposable')
        self.assertNotIn('unittest.mock',(ROOT/'fixture_dedicated_worker.py').read_text())
    def test_entrypoint_results_are_checked_without_printing_inputs(self):
        values={key:'synthetic-value' for key in worker._KEYS}
        success=SimpleNamespace(returncode=0,stdout=b'DEDICATED_DISPOSABLE_PHASE_PASSED\n',stderr=b'')
        denied=SimpleNamespace(returncode=1,stdout=b'',stderr=b'dedicated installer unavailable\n')
        with patch.object(worker.subprocess,'run',return_value=success) as run:
            worker.invoke('allocate','valid',values,'/tmp')
            self.assertEqual(run.call_args.args[0],['/usr/local/bin/lajur-dedicated-disposable','allocate'])
            self.assertEqual(run.call_args.kwargs['env']['LAJUR_LEDGER_0_PASSWORD'],'synthetic-value')
        with patch.object(worker.subprocess,'run',return_value=denied):
            worker.invoke('allocate','wrong',values,'/tmp')
            with self.assertRaises(RuntimeError):worker.invoke('allocate','valid',values,'/tmp')
        with patch.object(worker.subprocess,'run',return_value=success):
            with self.assertRaises(AssertionError):worker.invoke('allocate','wrong',values,'/tmp')
        leaked=SimpleNamespace(returncode=1,stdout=b'',stderr=b'synthetic-secret')
        with patch.object(worker.subprocess,'run',return_value=leaked):
            with self.assertRaises(AssertionError) as result:worker.invoke('allocate','wrong',values,'/tmp')
            self.assertNotIn('synthetic-secret',str(result.exception))
    def test_prepare_writes_no_private_key_to_anchor(self):
        source=(ROOT/'fixture_dedicated_prepare.py').read_text()
        shell=(ROOT/'db-dedicated-smoke.sh').read_text()
        self.assertNotIn('private.pem',source)
        self.assertIn('materialize(env)',source)
        self.assertIn('LAJUR_RELEASE_ANCHOR_SIGNATURE_B64',source)
        self.assertIn('PYTHONPATH=/app:/opt/lajur-private /usr/local/bin/python3 -B /opt/lajur-private/fixture_dedicated_prepare.py',shell)
    def test_tls_fixture_is_loopback_and_requires_verified_server(self):
        shell=(ROOT/'db-dedicated-smoke.sh').read_text()
        tls=(ROOT/'fixture_dedicated_tls.py').read_text()
        self.assertIn('listen_addresses=::1',shell)
        self.assertIn('hostnossl all all ::1/128 reject',shell)
        self.assertIn('fixture_dedicated_tls.py',shell)
        for requirement in ("sslmode='verify-full'","wrong.railway.internal","wrong.crt","sslmode']='disable'",'lajur_qa_migrator'):
            self.assertIn(requirement,tls)
    def test_tls_material_fixture_checks_existing_partial_and_symlink(self):
        shell=(ROOT/'db-dedicated-smoke.sh').read_text()
        fixture=(ROOT/'fixture_tls_materializer.py').read_text()
        self.assertIn('PYTHONPATH=/app:/opt/lajur-private /usr/local/bin/python3 -B /opt/lajur-private/fixture_tls_materializer.py',shell)
        for condition in ('fixture invalid TLS accepted','fixture overwrote existing TLS','fixture symlink accepted','fixture partial target accepted'):
            self.assertIn(condition,fixture)
if __name__=='__main__':unittest.main()
