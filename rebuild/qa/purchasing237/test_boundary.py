"""New source237 scope only. No DB/container in local cases."""
import importlib.util,unittest,copy
from pathlib import Path
p=Path(__file__).with_name("native.py");s=importlib.util.spec_from_file_location("p237",p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class Boundary(unittest.TestCase):
 def sample(self):
  h="f"*40;r=dict(full_name=m.REPO,private=False)
  env=dict(GITHUB_ACTIONS="true",RUNNER_ENVIRONMENT="github-hosted",GITHUB_EVENT_NAME="pull_request",GITHUB_REPOSITORY=m.REPO,CANDIDATE_SHA=h,GITHUB_RUN_ID="237",GITHUB_RUN_ATTEMPT="1")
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
  source=p.read_text();self.assertIn("PURCHASING237_NATIVE=",source);self.assertNotIn("PURCHASING233",source)
  self.assertEqual(m.identity(dict(GITHUB_RUN_ID="237",GITHUB_RUN_ATTEMPT="1"))[0],"lajur-p237-237-1")
class MetadataEvidence(unittest.TestCase):
 def test_existing_closed_metadata_map_is_preserved(self):
  m0={"kind":"metadata","data":{"0047_penjualan_fondasi":"a"*64}}
  self.assertEqual(m.safe_result((m0,)),[m0])
  self.assertIsNone(m.safe_result(None))
 def test_diagnostic_map_rejects_other_fields_and_values(self):
  for v in[{"kind":"business","data":{"0047_penjualan_fondasi":"a"*64}},{"kind":"metadata","data":{"customer_name":"a"*64}},{"kind":"metadata","data":{"0047_penjualan_fondasi":"not-a-digest"}},{"kind":"metadata","data":{},"extra":"data"}]:
   with self.assertRaises(RuntimeError):m.safe_result(v)
if __name__=="__main__":unittest.main()
