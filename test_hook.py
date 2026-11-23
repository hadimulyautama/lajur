"""Runs only harmless local command doubles; no PostgreSQL or network."""
import os,subprocess,tempfile,unittest
from pathlib import Path

ROOT=Path(__file__).parent
class Tests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.bin=self.root/'bin';self.bin.mkdir()
  self.env={'PATH':str(self.bin)+':/usr/bin:/bin','RAILWAY_PROJECT_ID':'5518c07b-e1c9-4876-ae5c-89ac304ca476','RAILWAY_ENVIRONMENT_ID':'af6da6db-b222-46e8-9a3c-779b9728c5f4','RAILWAY_SERVICE_ID':'cea611ae-b877-48fe-a67a-118ffc3844aa','RAILWAY_VOLUME_NAME':'lajur-postgres-qa-volume','RAILWAY_VOLUME_MOUNT_PATH':'/var/lib/postgresql'}
  self.executable('id','echo 0')
  self.executable('bootstrap','printf "BOOTSTRAP_UNCHANGED\\n"')
  self.executable('observer','printf "FIXTURE_OBSERVER\\n"')
  self.executable('timeout','shift; shift; shift; exec "$@"')
  self.executable('gosu','touch '+str(self.root/'ready-called')+'; exit 0')
  self.executable('preflight','printf "FIXTURE_PREFLIGHT\\n"')
  self.executable('sleep','exit 0')
  wrapper=(ROOT/'entrypoint-observed.sh').read_text().replace('/usr/bin/timeout',str(self.bin/'timeout')).replace('/usr/local/bin/lajur-preflight-observer',str(self.bin/'observer')).replace('/usr/local/bin/lajur-socket-bootstrap',str(self.bin/'bootstrap'))
  self.wrapper=self.root/'wrapper';self.wrapper.write_text(wrapper)
  observer=(ROOT/'preflight-observer.sh').read_text().replace('PATH=/usr/lib/postgresql/18/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin','PATH='+str(self.bin)+':/usr/bin:/bin').replace('/usr/bin/timeout',str(self.bin/'timeout')).replace('/usr/local/bin/gosu',str(self.bin/'gosu')).replace('/usr/local/bin/lajur-qa-readonly-preflight',str(self.bin/'preflight'))
  self.observer=self.root/'observer';self.observer.write_text(observer)
 def tearDown(self):self.temp.cleanup()
 def executable(self,name,body):
  p=self.bin/name;p.write_text('#!/bin/sh\n'+body+'\n');p.chmod(0o755)
 def run_script(self,path):return subprocess.run(['/bin/sh',str(path)],env=self.env,text=True,capture_output=True,timeout=5)
 def test_default_never_runs_observer(self):
  r=self.run_script(self.wrapper);self.assertEqual(r.returncode,0);self.assertEqual(r.stdout,'BOOTSTRAP_UNCHANGED\n')
 def test_exact_opt_in_does_not_prevent_bootstrap(self):
  self.env['LAJUR_QA_READONLY_PREFLIGHT']='once-v1';r=self.run_script(self.wrapper);self.assertEqual(r.returncode,0);self.assertCountEqual(r.stdout.splitlines(),['BOOTSTRAP_UNCHANGED','FIXTURE_OBSERVER'])
 def test_timeout_does_not_prevent_bootstrap(self):
  self.executable('timeout','exit 124');self.env['LAJUR_QA_READONLY_PREFLIGHT']='once-v1';r=self.run_script(self.wrapper);self.assertEqual(r.returncode,0);self.assertIn('BOOTSTRAP_UNCHANGED',r.stdout);self.assertIn('QA_PREFLIGHT_OBSERVER=HOLD',r.stdout)
 def test_wrong_service_never_checks_socket(self):
  self.env['RAILWAY_SERVICE_ID']='wrong';r=self.run_script(self.observer);self.assertNotEqual(r.returncode,0);self.assertFalse((self.root/'ready-called').exists())
 def test_ready_calls_preflight_once(self):
  r=self.run_script(self.observer);self.assertEqual(r.returncode,0);self.assertEqual(r.stdout,'FIXTURE_PREFLIGHT\n');self.assertTrue((self.root/'ready-called').exists())
 def test_never_ready_terminates_and_holds(self):
  self.executable('gosu','exit 1');r=self.run_script(self.observer);self.assertNotEqual(r.returncode,0);self.assertEqual(r.stdout,'QA_PREFLIGHT_OBSERVER=HOLD\nPREFLIGHT_STAGE=SOCKET_READY\n')
 def test_wrong_service_emits_only_scope_code(self):
  self.env['RAILWAY_SERVICE_ID']='wrong';r=self.run_script(self.observer)
  self.assertNotEqual(r.returncode,0);self.assertEqual(r.stdout,'QA_PREFLIGHT_OBSERVER=HOLD\nPREFLIGHT_STAGE=OBSERVER_SCOPE\n')
if __name__=='__main__':unittest.main()
