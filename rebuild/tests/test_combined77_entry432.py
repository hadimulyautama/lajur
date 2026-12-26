"""New code-only delta tests; no Factory doubles, socket, app, DB or native QA."""
import hashlib,importlib.util,os,pathlib,tempfile,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]/'tools/combined77_release'
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
e=load('entry432',ROOT/'beta77_entry432.py')
b=load('builder432',ROOT/'build_manifest432.py')
boot=load('boot432',ROOT/'boot432.py')
class Delta(unittest.TestCase):
 def test_wrong_target_rejected(self):
  with self.assertRaises(e.EntryHold):e.target_environment({},'install')
 def test_web_cannot_be_database_target(self):
  env=dict(RAILWAY_PROJECT_ID=e.PROJECT,RAILWAY_ENVIRONMENT_ID=e.ENVIRONMENT,RAILWAY_SERVICE_ID=e.WEB)
  with self.assertRaises(e.EntryHold):e.target_environment(env,'install')
 def test_operation_nonce_closed(self):
  for value in (None,'','../x','A'*32,'a'*31):
   with self.subTest(value=value),self.assertRaises(e.EntryHold):e.operation_id(value)
  self.assertEqual(e.operation_id('a'*32),'a'*32)
 def test_recovery_flags_do_not_modify_auth_or_input(self):
  original={'LAJUR_POSTING_ENABLED':'1','LAJUR_PURCHASING69_POSTING':'1',
   'LAJUR_BIAYA_BERULANG_RUNNER_ENABLED':'1','LAJUR_CSRF_SECRET':'opaque-unit-only',
   'LAJUR_ROLE_PASSWORDS_JSON':'opaque-unit-only','LAJUR_PUBLIC_HOST':'existing-origin'}
  child=e.recovery_environment(original)
  self.assertEqual(original['LAJUR_POSTING_ENABLED'],'1')
  self.assertEqual(child['LAJUR_BIAYA_BERULANG_RUNNER_ENABLED'],'0')
  for key in ('LAJUR_POSTING_ENABLED','LAJUR_PURCHASING69_POSTING'):self.assertEqual(child[key],original[key])
  self.assertEqual(child['LAJUR_RECOVERY_MODE'],'readonly-v1')
  for key in ('LAJUR_CSRF_SECRET','LAJUR_ROLE_PASSWORDS_JSON','LAJUR_PUBLIC_HOST'):self.assertEqual(child[key],original[key])
 def test_build_manifest_rejects_absent_candidate_before_file_reads(self):
  with self.assertRaises(ValueError):b.build('', '/missing','/missing','/missing','/missing')
 def test_application_boot_cannot_install(self):
  with self.assertRaises(ValueError):boot.command('install',{},b'{}',pathlib.Path('/app/release/beta77_entry432.py'))
 def test_recover_refuses_before_platform_or_launcher(self):
  with self.assertRaisesRegex(e.EntryHold,'recovery mutation boundary'):
   e.require_recovery_manifest({})
if __name__=='__main__':unittest.main()
