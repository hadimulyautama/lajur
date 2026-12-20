import hashlib,json,pathlib,tempfile,unittest
from fixture_binding256 import validate,FixtureHeld
ROOT=pathlib.Path(__file__).resolve().parent
SHA="a"*40
REF="hadimulyautama/lajur/.github/workflows/runtime256-fixture.yml@refs/heads/qa/runtime256-fixture"
BASELINE_VALIDATOR_SOURCE='"""Proposed owned-fixture DB binding validator. NOT activated in app/db.py.\nNot platform authorization, not independent attestation. A reviewed factory must\nverify the real hosted job and physical fixture before producing this receipt.\nProduction configuration/host policy remains unchanged.\n"""\nfrom dataclasses import dataclass,field\nfrom pathlib import Path\nimport hashlib,json,os,re,stat\n\nclass FixtureHeld(ValueError): pass\n\n@dataclass(frozen=True)\nclass OwnedBinding:\n    host:str\n    nama:str\n    pengguna:str\n    sandi:str=field(repr=False)\n    ca:str\n    sslmode:str="verify-full"\n\ndef validate(values, receipt_path, *, approved_workflow_ref, candidate_sha):\n    def need(ok, message):\n        if not ok: raise FixtureHeld(message)\n    need(not any(k.startswith(("RAILWAY_","PG")) for k in values),"External/hosted DB overrides forbidden")\n    need(values.get("GITHUB_ACTIONS")=="true" and values.get("RUNNER_ENVIRONMENT")=="github-hosted","Owned hosted job required")\n    need(values.get("GITHUB_REPOSITORY")=="hadimulyautama/lajur","Wrong repository")\n    need(values.get("GITHUB_WORKFLOW_REF")==approved_workflow_ref,"Wrong reviewed workflow")\n    need(re.fullmatch(r"[0-9a-f]{40}",candidate_sha) is not None and values.get("CANDIDATE_SHA")==candidate_sha,"Source binding mismatch")\n    run=values.get("GITHUB_RUN_ID",""); attempt=values.get("GITHUB_RUN_ATTEMPT","")\n    need(run.isdigit() and attempt.isdigit(),"Missing run identity")\n    path=Path(receipt_path)\n    need(path.is_absolute() and not path.is_symlink() and path.is_file(),"Owned receipt required")\n    parent=path.parent\n    need(not parent.is_symlink() and parent.is_dir(),"Unsafe fixture root")\n    for target,mode in ((parent,0o700),(path,0o600)):\n        s=target.stat()\n        need(s.st_uid==os.getuid() and stat.S_IMODE(s.st_mode)==mode,"Foreign or exposed fixture receipt")\n    need(path.stat().st_size<=16384,"Unexpected receipt size")\n    def unique(pairs):\n        result={}\n        for k,v in pairs:\n            need(k not in result,"Duplicate receipt key")\n            result[k]=v\n        return result\n    data=json.loads(path.read_text(),object_pairs_hook=unique)\n    keys={"kind","run_id","attempt","candidate","fixture","host","database","identity_role","ca","ca_sha256","sslmode"}\n    need(type(data)is dict and set(data)==keys,"Wrong receipt contract")\n    need(data["kind"]=="owned_fullapp_fixture256_proposal","Wrong receipt kind")\n    need((data["run_id"],data["attempt"],data["candidate"])==(run,attempt,candidate_sha),"Stale/foreign fixture")\n    need(data["fixture"]=="lajur-app256-"+run+"-"+attempt,"Wrong owned fixture name")\n    need(data["host"]=="localhost" and data["database"]=="postgres" and data["identity_role"]=="lajur_pilot_identity","Wrong loopback identity target")\n    need(data["sslmode"]=="verify-full","TLS verification required")\n    ca=Path(data["ca"])\n    need(ca.is_absolute() and not ca.is_symlink() and ca.is_file() and ca.parent.resolve()==parent.resolve(),"CA must belong to owned fixture")\n    need(ca.stat().st_size<=65536 and hashlib.sha256(ca.read_bytes()).hexdigest()==data["ca_sha256"],"CA mismatch")\n    need(values.get("LAJUR_DB_HOST")==data["host"] and values.get("LAJUR_DB_NAME")==data["database"] and values.get("LAJUR_DB_USER")==data["identity_role"] and values.get("LAJUR_DB_CA")==str(ca),"Caller/receipt mismatch")\n    password=values.get("LAJUR_DB_PASSWORD","")\n    need(type(password)is str and 16<=len(password)<=256 and not any(c in password for c in "\\x00\\r\\n"),"Missing synthetic role credential")\n    return OwnedBinding(data["host"],data["database"],data["identity_role"],password,str(ca))\n'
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
 def alias_fixture(self):
  real=self.root/"real";real.mkdir(mode=0o700)
  private=real/"private";private.mkdir(mode=0o700)
  ca=private/"ca.pem";ca.write_bytes(self.ca.read_bytes())
  alias=self.root/"alias";alias.symlink_to(real,target_is_directory=True)
  self.path=alias/"private"/"receipt.json"
  self.env["LAJUR_DB_CA"]=str(alias/"private"/"ca.pem")
  self.data["ca"]=self.env["LAJUR_DB_CA"];self.write()
 def test_symlink_ancestor_is_held(self):
  self.alias_fixture()
  # Newly reproduce the review finding on exact previous validator, not old suites.
  import types,sys
  self.assertEqual(hashlib.sha256(BASELINE_VALIDATOR_SOURCE.encode()).hexdigest(),"f797fb0b3a252bccfd9c844bea943131dd01b6df939003b32f31abba018da1da")
  module=types.ModuleType("before_qa256");sys.modules[module.__name__]=module
  try:
   exec(compile(BASELINE_VALIDATOR_SOURCE,"baseline256-reproducer","exec"),module.__dict__)
   previous=module.validate(self.env,self.path,approved_workflow_ref=REF,candidate_sha=SHA)
   self.assertEqual(previous.ca,self.env["LAJUR_DB_CA"])
  finally:sys.modules.pop(module.__name__,None)
  with self.assertRaises(FixtureHeld):self.call()
 def test_writable_ancestor_is_held(self):
  parent=self.root/"mutable";parent.mkdir(mode=0o777);parent.chmod(0o777)
  private=parent/"private";private.mkdir(mode=0o700)
  ca=private/"ca.pem";ca.write_bytes(self.ca.read_bytes())
  self.path=private/"receipt.json";self.data["ca"]=str(ca);self.env["LAJUR_DB_CA"]=str(ca);self.write()
  with self.assertRaises(FixtureHeld):self.call()
 def test_ca_symlink_is_held(self):
  original=self.ca.read_bytes();real=self.root/"actual-ca";real.write_bytes(original)
  self.ca.unlink();self.ca.symlink_to(real)
  with self.assertRaises(FixtureHeld):self.call()
if __name__=="__main__":unittest.main(verbosity=2)
