"""Offline tests for non-listening startup hold; no network or PostgreSQL."""
import ast,json,os,signal,subprocess,sys,unittest
from pathlib import Path
from unittest.mock import patch
import dedicated_public_hold as h

class Tests(unittest.TestCase):
    def doc(self,private=False):return {key:'cHVibGlj' for key in h._ANCHOR+h._START+(h._PRIVATE if private else ())}
    def test_direct_complete_public_inputs_do_not_wait(self):
        values=self.doc();values['RAILWAY_DEPLOYMENT_ID']='fixture'
        with patch.object(h,'_read') as read:self.assertEqual(h.await_public(values),values);read.assert_not_called()
    def test_root_owned_inbox_values_do_not_override_deployment(self):
        doc=self.doc(True);env={'RAILWAY_DEPLOYMENT_ID':'fixture'}
        with patch.object(h,'_read',return_value=json.dumps(doc).encode()) as read:
            result=h.await_public(env,private=True);self.assertEqual(result['RAILWAY_DEPLOYMENT_ID'],'fixture');self.assertEqual(result['LAJUR_PG_PRIVATE_PLAN_B64'],'cHVibGlj')
            read.assert_called_once_with('/run/lajur-inbox','public.json',0,524288)
    def test_timeout_no_database_or_process_start(self):
        with patch.object(h,'_read',side_effect=FileNotFoundError),patch.object(h.time,'monotonic',side_effect=[0,0,1]),patch.object(h.time,'sleep') as sleep:
            with self.assertRaises(TimeoutError):h.await_public({},timeout=1)
            sleep.assert_called_once_with(1)
    def test_partial_or_credentials_rejected(self):
        with self.assertRaises(ValueError):h.await_public({h._START[0]:'cHVibGlj'})
        doc=self.doc();doc['DATABASE_PASSWORD']='do-not-accept'
        with patch.object(h,'_read',return_value=json.dumps(doc).encode()),self.assertRaises(ValueError):h.await_public({})
    def test_interrupt_not_swallowed(self):
        with patch.object(h,'_read',side_effect=KeyboardInterrupt),self.assertRaises(KeyboardInterrupt):h.await_public({})
    def test_hold_process_terminates_on_sigterm_without_starting_server(self):
        code="import dedicated_public_hold as h; h.ROOT='/nonexistent-lajur-test-inbox'; print('HOLD',flush=True); h.await_public({},timeout=10)"
        env={'PATH':'/usr/bin:/bin','PYTHONPATH':os.pathsep.join(sys.path)}
        process=subprocess.Popen([sys.executable,'-B','-c',code],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            self.assertEqual(process.stdout.readline().strip(),'HOLD')
            process.send_signal(signal.SIGTERM)
            self.assertEqual(process.wait(timeout=5),-signal.SIGTERM)
        finally:
            if process.poll() is None:process.kill();process.wait(timeout=5)
            process.stdout.close();process.stderr.close()
        source=Path(h.__file__).read_text();tree=ast.parse(source)
        imports=[alias.name for node in ast.walk(tree) if isinstance(node,(ast.Import,ast.ImportFrom)) for alias in node.names]
        self.assertNotIn('socket',imports);self.assertNotIn('subprocess',imports)
if __name__=='__main__':unittest.main()
