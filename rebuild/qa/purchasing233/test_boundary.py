"""Only new boundary contracts; no DB/Docker/old suites imported or executed."""
import importlib.util,copy,unittest
from pathlib import Path
p=Path(__file__).with_name("native.py");s=importlib.util.spec_from_file_location("p233",p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class Boundary(unittest.TestCase):
 def fixture(self):
  h="f"*40;r=dict(full_name=m.REPO,private=False)
  env=dict(GITHUB_ACTIONS="true",RUNNER_ENVIRONMENT="github-hosted",GITHUB_EVENT_NAME="pull_request",GITHUB_REPOSITORY=m.REPO,CANDIDATE_SHA=h,GITHUB_RUN_ID="123",GITHUB_RUN_ATTEMPT="1")
  event=dict(action="opened",repository=r,pull_request=dict(base=dict(sha=m.PARENT,ref="qa/purchasing228-defaults"),head=dict(sha=h,ref=m.BRANCH,repo=r)))
  return env,event
 def test_exact_public_fixture_event(self):
  e,p=self.fixture();self.assertEqual(m.boundary(e,p),"f"*40)
 def test_wrong_private_foreign_source_is_held(self):
  for key,val in [("private",True),("full_name","other/repo")]:
   e,p=self.fixture();p=copy.deepcopy(p);p["pull_request"]["head"]["repo"][key]=val
   with self.assertRaises(RuntimeError):m.boundary(e,p)
 def test_wrong_base_and_unapproved_branch_are_held(self):
  for part,key,val in [("base","sha","a"*40),("base","ref","main"),("head","ref","release")]:
   e,p=self.fixture();p[ "pull_request"][part][key]=val
   with self.assertRaises(RuntimeError):m.boundary(e,p)
 def test_hosted_env_fake_runner_and_missing_run_are_held(self):
  for key,val in [("PGHOST","example"),("RAILWAY_PROJECT_ID","example"),("LAJUR_OVERRIDE","1"),("RUNNER_ENVIRONMENT","self-hosted"),("GITHUB_RUN_ID","")]:
   e,p=self.fixture();e[key]=val
   with self.assertRaises(RuntimeError):m.boundary(e,p)
if __name__=="__main__":unittest.main()
