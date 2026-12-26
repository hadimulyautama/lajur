"""Only new artifact/hosted-scope/integrity boundary tests; no DB or old suite."""
import copy,json,os,shutil,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT/'rebuild'))
from app import startup75 as s
class Boundaries(unittest.TestCase):
 def test_real_frozen_artifact_accepts_then_rejects_tampering(self):
  source=Path(os.environ['STARTUP75_ARTIFACT'])
  manifest,sql=s.load_artifact(source)
  self.assertEqual(manifest['sql_sha256'],s.SQL_SHA)
  self.assertTrue(sql.startswith(b'\\set ON_ERROR_STOP on\nBEGIN;'))
  with tempfile.TemporaryDirectory(prefix='startup75-artifact-test-')as d:
   p=Path(d)
   for name in ['manifest.json','approved75.psql']:shutil.copyfile(source/name,p/name)
   (p/'approved75.psql').write_bytes(sql+b'\n')
   with self.assertRaises(s.StartupHeld):s.load_artifact(p)
   shutil.copyfile(source/'approved75.psql',p/'approved75.psql')
   altered=copy.deepcopy(manifest);altered['source_conditions']=[]
   (p/'manifest.json').write_text(json.dumps(altered))
   with self.assertRaises(s.StartupHeld):s.load_artifact(p)
 def test_unapproved_hosted_target_stops_before_connect(self):
  with patch.dict(os.environ,{},clear=True):
   with self.assertRaisesRegex(s.StartupHeld,'Wrong Railway target'):s.main()
  with patch.dict(os.environ,{**s.TARGET,'RAILWAY_SERVICE_ID':'foreign'},clear=True):
   with self.assertRaisesRegex(s.StartupHeld,'Wrong Railway target'):s.main()
 def test_old_facts_sequences_and_system_identity_must_match(self):
  before={'tables':{'migrasi_modul':{'count':71},'jurnal':{'count':2,'sha256':'old'}},'sequences':{'nomor':[2,True]},'system_security':{'role_oid':123}}
  after=copy.deepcopy(before);after['tables']['migrasi_modul']={'count':72};after['tables']['pajak_pasangan']={'count':0}
  s.same_facts(before,after)
  for key,value in [('tables',{'jurnal':{'count':1,'sha256':'changed'}}),('sequences',{'nomor':[3,True]}),('system_security',{'role_oid':999})]:
   bad=copy.deepcopy(after);bad[key]=value
   with self.assertRaises(s.StartupHeld):s.same_facts(before,bad)
 def test_state_path_cannot_follow_symlink_or_accept_shared_directory(self):
  with tempfile.TemporaryDirectory(prefix='startup75-state-test-')as d:
   p=Path(d);target=p/'target';target.mkdir(mode=0o700);link=p/'link';link.symlink_to(target,target_is_directory=True)
   with self.assertRaises(s.StartupHeld):s.secure_dir(link)
   target.chmod(0o755)
   with self.assertRaises(s.StartupHeld):s.secure_dir(target)
if __name__=='__main__':unittest.main()
