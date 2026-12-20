"""Only NEW harness boundary cases; no product/native-suite rerun."""
import copy,importlib.util,unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location("p227_native",Path(__file__).with_name("native.py"))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Boundary(unittest.TestCase):
 def setUp(self):
  self.env=dict(GITHUB_ACTIONS="true",RUNNER_ENVIRONMENT="github-hosted",GITHUB_EVENT_NAME="pull_request",GITHUB_REPOSITORY=m.REPO,GITHUB_RUN_ID="123",GITHUB_RUN_ATTEMPT="1",CANDIDATE_SHA="a"*40)
  self.event=dict(action="opened",repository=dict(full_name=m.REPO,private=False),pull_request=dict(base=dict(sha=m.BASE,ref="diag/worker-metadata100"),head=dict(sha="a"*40,ref=m.BRANCH,repo=dict(full_name=m.REPO,private=False))))
 def test_exact_new_scope(self):self.assertEqual(m.boundary(self.env,self.event),"a"*40)
 def test_wrong_base_and_private_or_foreign_repository(self):
  for mutation in ("base","private","foreign","branch","head"):
   x=copy.deepcopy(self.event)
   if mutation=="base":x["pull_request"]["base"]["sha"]="b"*40
   if mutation=="private":x["repository"]["private"]=True
   if mutation=="foreign":x["pull_request"]["head"]["repo"]["full_name"]="elsewhere/lajur"
   if mutation=="branch":x["pull_request"]["head"]["ref"]="diag/worker-metadata100"
   if mutation=="head":x["pull_request"]["head"]["sha"]="b"*40
   with self.subTest(mutation=mutation),self.assertRaises(RuntimeError):m.boundary(self.env,x)
 def test_no_local_forging_in_runner_entry(self):
  for key,value in (("GITHUB_ACTIONS","false"),("RUNNER_ENVIRONMENT","self-hosted"),("GITHUB_EVENT_NAME","workflow_dispatch"),("GITHUB_RUN_ID","not-a-run")):
   with self.subTest(key=key),self.assertRaises(RuntimeError):m.boundary(dict(self.env,**{key:value}),self.event)
 def test_hosted_database_override_rejected(self):
  for key in ("RAILWAY_PROJECT_ID","PGHOST","PGPASSWORD","LAJUR_DATABASE_URL"):
   with self.subTest(key=key),self.assertRaises(RuntimeError):m.boundary(dict(self.env,**{key:"forbidden"}),self.event)
 def test_cleanup_identity_is_exact_and_rejects_path_input(self):
  self.assertEqual(m.identity(self.env),("lajur-p227-123-1","lajur-p227-123-1-data","lajur-p227-123-1:qa"))
  with self.assertRaises(RuntimeError):m.identity(dict(self.env,GITHUB_RUN_ID="../foreign"))
if __name__=="__main__":unittest.main()
