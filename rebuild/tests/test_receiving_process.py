"""Local process/credential boundary; no DB, remote service or financial write."""
import os,signal,subprocess,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import receiving_process as runtime
class ReceivingProcess(unittest.TestCase):
 def test_only_required_configuration_enters_rust(self):
  values=dict(PATH='/usr/bin',LAJUR_DB_HOST='fixture.railway.internal',LAJUR_DB_NAME='lajur_test',LAJUR_ROLE_PASSWORDS_JSON='public-fixture',
              PGHOSTADDR='forged',PGOPTIONS='forged',LAJUR_DB_PASSWORD='not-for-child',LAJUR_SYSTEM_PASSWORDS_JSON='not-for-child',HTTP_PROXY='forged',UNRELATED='forged')
  env=runtime.child_environment(values,'public-key','a'*32,12345)
  self.assertTrue(set(env)<=set(runtime.KEEP)|{'LAJUR_INTERNAL_KEY','LAJUR_INTERNAL_BOOT','LAJUR_RECEIVING_INTERNAL_PORT'})
  self.assertFalse(any(k.startswith('PG')for k in env))
  self.assertNotIn('LAJUR_DB_PASSWORD',env);self.assertNotIn('LAJUR_SYSTEM_PASSWORDS_JSON',env)
 def test_only_own_started_child_group_is_stopped(self):
  child=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)'],start_new_session=True)
  try:
   runtime.stop_child(child)
   self.assertIsNotNone(child.poll());self.assertLess(child.returncode,0)
  finally:
   if child.poll()is None:child.kill();child.wait(timeout=2)
 def test_exited_child_is_not_signalled_again(self):
  child=subprocess.Popen([sys.executable,'-c','pass'],start_new_session=True);child.wait(timeout=2)
  with patch.object(runtime.os,'killpg')as kill:runtime.stop_child(child);kill.assert_not_called()
 def test_missing_runtime_never_starts_web_or_modifies_channel(self):
  before={k:v for k,v in os.environ.items()if k.startswith('LAJUR_INTERNAL')}
  with patch.object(runtime,'BINARY','/not-an-installed-receiving-runtime'),patch.object(runtime.subprocess,'Popen')as spawn:
   with self.assertRaises(SystemExit):runtime.serve('12345')
   spawn.assert_not_called()
  self.assertEqual({k:v for k,v in os.environ.items()if k.startswith('LAJUR_INTERNAL')},before)
