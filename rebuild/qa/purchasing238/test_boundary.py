"""New source238 scope only. No DB/container in local cases."""
import importlib.util,unittest,copy
from pathlib import Path
p=Path(__file__).with_name("native.py");s=importlib.util.spec_from_file_location("p238",p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class Boundary(unittest.TestCase):
 def sample(self):
  h="f"*40;r=dict(full_name=m.REPO,private=False)
  env=dict(GITHUB_ACTIONS="true",RUNNER_ENVIRONMENT="github-hosted",GITHUB_EVENT_NAME="pull_request",GITHUB_REPOSITORY=m.REPO,CANDIDATE_SHA=h,GITHUB_RUN_ID="238",GITHUB_RUN_ATTEMPT="1")
  event=dict(action="opened",repository=r,pull_request=dict(base=dict(sha=m.PARENT,ref="review/purchasing236-product"),head=dict(sha=h,ref=m.BRANCH,repo=r)));return env,event
 def test_scoped_public_source_is_accepted(self):
  e,p=self.sample();self.assertEqual(m.boundary(e,p),"f"*40)
 def test_foreign_or_private_repository_is_held(self):
  for key,v in[("full_name","other/repo"),("private",True)]:
   e,p=self.sample();p=copy.deepcopy(p);p["pull_request"]["head"]["repo"][key]=v
   with self.assertRaises(RuntimeError):m.boundary(e,p)
 def test_parent_branch_sha_and_runner_binding_are_closed(self):
  for section,key,val in[("base","sha","a"*40),("base","ref","main"),("head","ref","release")]:
   e,p=self.sample();p["pull_request"][section][key]=val
   with self.assertRaises(RuntimeError):m.boundary(e,p)
 def test_no_hosted_database_or_fake_runner_scope(self):
  for key,val in[("PGHOST","example"),("RAILWAY_PROJECT_ID","example"),("LAJUR_SCOPE","override"),("RUNNER_ENVIRONMENT","self-hosted"),("GITHUB_RUN_ATTEMPT","")]:
   e,p=self.sample();e[key]=val
   with self.assertRaises(RuntimeError):m.boundary(e,p)
 def test_factory_and_capture_use_same_new_namespace(self):
  source=p.read_text();self.assertIn("PURCHASING238_NATIVE=",source);self.assertNotIn("PURCHASING233",source)
  self.assertEqual(m.identity(dict(GITHUB_RUN_ID="238",GITHUB_RUN_ATTEMPT="1"))[0],"lajur-p238-238-1")
class SourceInputs(unittest.TestCase):
 def test_controlled_catalogue_preserves_old_set_and_adds_everyG1entry(self):
  import json
  root=p.resolve().parents[3];sys_path=str(root/"rebuild/tools")
  import sys
  sys.path.insert(0,sys_path)
  import purchasing77_source as source
  query,names=source.controlled_query()
  old=json.loads((root/"rebuild/app/next110_startup_reference.json").read_text())["controlled_names"]
  self.assertTrue(set(old).issubset(names))
  self.assertEqual(len(names),len(set(names)))
  self.assertIn("relation:lajur.profil_akun_pembelian77",names)
  self.assertIn("function:lajur._baca_uang_muka_inti76_77(text,jsonb)",names)
  self.assertTrue(query.endswith("SELECT v FROM fingerprint\n"))
 def test_changed_or_missing_source_is_rejected(self):
  import sys,tempfile
  sys.path.insert(0,str(p.resolve().parents[3]/"rebuild/tools"))
  import purchasing77_source as source
  original=source.ROOT
  try:
   with tempfile.TemporaryDirectory()as tmp:
    source.ROOT=Path(tmp)
    with self.assertRaises(FileNotFoundError):source.inputs()
    for path in source.SQL_PINS:
     f=Path(tmp)/path;f.parent.mkdir(parents=True,exist_ok=True);f.write_text("unreviewed")
    with self.assertRaises(ValueError):source.inputs()
  finally:source.ROOT=original
if __name__=="__main__":unittest.main()
