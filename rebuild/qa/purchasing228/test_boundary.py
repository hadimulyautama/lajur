import copy,importlib.util,unittest
from pathlib import Path
p=Path(__file__).with_name("native.py")
s=importlib.util.spec_from_file_location("p228",p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class Boundary(unittest.TestCase):
 def setUp(self):
  self.env=dict(GITHUB_ACTIONS="true",RUNNER_ENVIRONMENT="github-hosted",GITHUB_EVENT_NAME="pull_request",GITHUB_REPOSITORY=m.REPO,GITHUB_RUN_ID="456",GITHUB_RUN_ATTEMPT="1",CANDIDATE_SHA="b"*40)
  self.event=dict(action="opened",repository=dict(full_name=m.REPO,private=False),pull_request=dict(base=dict(sha=m.QA_BASE,ref="qa/purchasing227-native"),head=dict(sha="b"*40,ref=m.BRANCH,repo=dict(full_name=m.REPO,private=False))))
 def test_new_seven_file_scope_is_separate_from_baseline_capture(self):
  self.assertEqual(m.boundary(self.env,self.event),"b"*40)
  self.assertEqual(len(m.PATHS),7)
  self.assertEqual(set(m.SQL_PINS),{"rebuild/migrations/0077_supplier_default_accounts.sql","backend/migrations/pending_purchase_default_guards77.sql","backend/migrations/pending_purchase_defaults_reader77.sql"})
 def test_wrong_public_base_or_branch_fails_closed(self):
  for key in ("base","head"):
   e=copy.deepcopy(self.event)
   if key=="base":e["pull_request"]["base"]["sha"]=m.BASE
   else:e["pull_request"]["head"]["ref"]="diag/worker-metadata100"
   with self.subTest(key=key),self.assertRaises(RuntimeError):m.boundary(self.env,e)
 def test_no_hosted_or_local_execution(self):
  for changed in (dict(RAILWAY_PROJECT_ID="forbidden"),dict(PGHOST="forbidden"),dict(RUNNER_ENVIRONMENT="self-hosted")):
   with self.subTest(changed=changed),self.assertRaises(RuntimeError):m.boundary(dict(self.env,**changed),self.event)
 def test_inside_requires_host_attested_owned_fixture(self):
  e=dict(P228_SCOPE="OWNED_ACTIONS_SOCKET_ONLY",P228_HEAD="c"*40,P228_RUN="456",P228_ATTEMPT="1",P228_FIXTURE="lajur-p227-456-1")
  m.inside_boundary(e,999)
  for bad in (dict(P228_SCOPE="manual"),dict(P228_FIXTURE="foreign"),dict(P228_RUN="../other"),dict(RAILWAY_PROJECT_ID="forbidden")):
   with self.subTest(bad=bad),self.assertRaises(RuntimeError):m.inside_boundary(dict(e,**bad),999)
 def test_inside_refuses_root_before_database_import(self):
  with self.assertRaises(RuntimeError):m.inside_boundary({},0)
if __name__=="__main__":unittest.main()
