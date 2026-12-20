import hashlib,json,pathlib,tempfile,unittest
from fixture_binding256 import validate,FixtureHeld
ROOT=pathlib.Path(__file__).resolve().parent
SHA="a"*40
REF="hadimulyautama/lajur/.github/workflows/runtime256-fixture.yml@refs/heads/qa/runtime256-fixture"
class Binding(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(prefix="unit256-",dir=ROOT);self.root=pathlib.Path(self.tmp.name);self.root.chmod(0o700)
  self.ca=self.root/"synthetic-test-ca.txt";self.ca.write_text("Unit-only CA bytes; not a certificate or live TLS fixture")
  self.path=self.root/"receipt.json"
  self.env={"GITHUB_ACTIONS":"true","RUNNER_ENVIRONMENT":"github-hosted","GITHUB_REPOSITORY":"hadimulyautama/lajur","GITHUB_WORKFLOW_REF":REF,"GITHUB_RUN_ID":"123","GITHUB_RUN_ATTEMPT":"1","CANDIDATE_SHA":SHA,"LAJUR_DB_HOST":"localhost","LAJUR_DB_NAME":"postgres","LAJUR_DB_USER":"lajur_pilot_identity","LAJUR_DB_PASSWORD":"unit-secret-is-not-real","LAJUR_DB_CA":str(self.ca)}
  self.data={"kind":"owned_fullapp_fixture256_proposal","run_id":"123","attempt":"1","candidate":SHA,"fixture":"lajur-app256-123-1","host":"localhost","database":"postgres","identity_role":"lajur_pilot_identity","ca":str(self.ca),"ca_sha256":hashlib.sha256(self.ca.read_bytes()).hexdigest(),"sslmode":"verify-full"}
  self.write()
 def write(self):self.path.write_text(json.dumps(self.data));self.path.chmod(0o600)
 def call(self):return validate(self.env,self.path,approved_workflow_ref=REF,candidate_sha=SHA)
 def tearDown(self):self.tmp.cleanup()
 def test_proposed_binding_and_secret_repr(self):
  v=self.call();self.assertEqual(v.sslmode,"verify-full");self.assertNotIn(self.env["LAJUR_DB_PASSWORD"],repr(v))
 def test_missing_receipt_stops(self):
  self.path.unlink()
  with self.assertRaises(FixtureHeld):self.call()
 def test_external_overrides_are_held(self):
  for k,v in [("RAILWAY_PROJECT_ID","synthetic"),("PGHOSTADDR","192.0.2.1"),("PGSSLMODE","disable")]:
   with self.subTest(k=k):
    self.env[k]=v
    with self.assertRaises(FixtureHeld):self.call()
    del self.env[k]
 def test_job_and_source_mismatch_are_held(self):
  for k,v in [("GITHUB_ACTIONS","false"),("RUNNER_ENVIRONMENT","self-hosted"),("GITHUB_REPOSITORY","other/repo"),("GITHUB_WORKFLOW_REF","other"),("CANDIDATE_SHA","b"*40)]:
   with self.subTest(k=k):
    before=self.env[k];self.env[k]=v
    with self.assertRaises(FixtureHeld):self.call()
    self.env[k]=before
 def test_stale_or_unsafe_target_is_held(self):
  for k,v in [("run_id","999"),("database","other"),("host","outside.invalid"),("identity_role","postgres"),("sslmode","require")]:
   with self.subTest(k=k):
    before=self.data[k];self.data[k]=v;self.write()
    with self.assertRaises(FixtureHeld):self.call()
    self.data[k]=before;self.write()
 def test_exposed_or_modified_ca_is_held(self):
  self.path.chmod(0o644)
  with self.assertRaises(FixtureHeld):self.call()
  self.path.chmod(0o600);self.ca.write_text("changed")
  with self.assertRaises(FixtureHeld):self.call()
if __name__=="__main__":unittest.main(verbosity=2)
