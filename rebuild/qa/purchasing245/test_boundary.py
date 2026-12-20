"""New unbilled245 scope only. No DB/container in local cases."""
import importlib.util,unittest,copy
from pathlib import Path
p=Path(__file__).with_name("native.py");s=importlib.util.spec_from_file_location("p245",p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class Boundary(unittest.TestCase):
 def sample(self):
  h="f"*40;r=dict(full_name=m.REPO,private=False)
  env=dict(GITHUB_ACTIONS="true",RUNNER_ENVIRONMENT="github-hosted",GITHUB_EVENT_NAME="pull_request",GITHUB_REPOSITORY=m.REPO,CANDIDATE_SHA=h,GITHUB_RUN_ID="241",GITHUB_RUN_ATTEMPT="1")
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
  source=p.read_text();self.assertTrue("PURCHASING245_NATIVE="in source,"New245 receipt namespace absent");self.assertNotIn("PURCHASING233",source)
  self.assertEqual(m.identity(dict(GITHUB_RUN_ID="241",GITHUB_RUN_ATTEMPT="1"))[0],"lajur-p245-241-1")

if __name__=="__main__":unittest.main()
