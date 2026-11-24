import contextlib, io, json, subprocess, unittest
from unittest.mock import patch
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import followup_release as f
import orchestrate_release as r
import web_release_gate as g

class FakeClient:
 def __init__(self): self.calls=[]
 def call(self,names,args):
  self.calls.append(names[0]);
  if names[0]=='get-staged-changes':
   names=['LAJUR_PUBLIC_HOST','LAJUR_DB_HOST','LAJUR_DB_NAME','LAJUR_DB_USER','LAJUR_DB_SERVICE_ID','LAJUR_POSTING_ENABLED','LAJUR_DB_CA_PEM','LAJUR_CSRF_SECRET','LAJUR_DB_PASSWORD','LAJUR_ROLE_PASSWORDS_JSON']
   return {'environment':{'id':r.ENVIRONMENT},'staged':{'status':'STAGED','patchId':'example'},'destructive':False,'sharedVariables':[],'privateNetworkDisabled':None,'resources':[{'id':r.WEB,'kind':'service','action':'update','changes':[{'path':'services.'+r.WEB+'.variables.'+n+'.encryptedValue','type':'added','to':'[redacted]'} for n in names]+[{'path':'services.'+r.WEB+'.variables.'+n+'.isSealed','type':'added','to':'[redacted]'} for n in ['LAJUR_CSRF_SECRET','LAJUR_DB_PASSWORD','LAJUR_ROLE_PASSWORDS_JSON']]}]}
  return {'staged':{'config':{'source':{'repo':r.REPO,'branch':r.BRANCH,'commitSha':g.WEB_SHA},'build':{'dockerfilePath':'rebuild/Dockerfile'},'deploy':{'healthcheckPath':'/health'}}}}
class FollowupTests(unittest.TestCase):
 def test_one_web_patch_over_stdin(self):
  client=FakeClient(); receipt=r.signed_receipt('x'*40,g.WEB_SHA,r.PRIVATE_HOST,'fixture','old'); p=r.build_web_patch('x'*40,receipt); calls=[]
  def run(command,**kw):
   calls.append((command,json.loads(kw['input'])));return subprocess.CompletedProcess(command,0,json.dumps({'staged':True,'committed':False,'environmentId':r.ENVIRONMENT,'environmentName':'accounting'}).encode(),b'secret not printed')
  self.assertEqual(f.stage(client,p,run),'example');self.assertEqual(len(calls),1);self.assertEqual(set(calls[0][1]['services']),{r.WEB});self.assertIn('--stage',calls[0][0])
 def test_wrong_target_never_invokes_cli(self):
  seen=[]
  with self.assertRaises(ValueError):f.stage(FakeClient(),{'services':{r.DB:{}}},lambda *a,**k:seen.append(1))
  self.assertEqual(seen,[])
 def test_cli_rejection_does_not_dump_stderr(self):
  p={'services':{r.WEB:{}}}; captured=io.StringIO()
  with contextlib.redirect_stderr(captured):
   with self.assertRaises(ValueError): f.stage(FakeClient(),p,lambda cmd,**k:subprocess.CompletedProcess(cmd,1,b'',b'confidential fixture'))
  self.assertNotIn('confidential',captured.getvalue())
 def test_missing_or_unexpected_redacted_field_rejected(self):
  receipt=r.signed_receipt('x'*40,g.WEB_SHA,r.PRIVATE_HOST,'fixture','old'); p=r.build_web_patch('x'*40,receipt)
  def run(cmd,**kw): return subprocess.CompletedProcess(cmd,0,json.dumps({'staged':True,'committed':False,'environmentId':r.ENVIRONMENT,'environmentName':'accounting'}).encode(),b'')
  for variant in ('missing','duplicate','extra'):
   class Altered(FakeClient):
    def call(self,names,args):
     v=super().call(names,args)
     if names[0]=='get-staged-changes':
      changes=v['resources'][0]['changes']
      if variant=='missing': changes.pop()
      elif variant=='duplicate': changes.append(dict(changes[0]))
      else: changes.append({'path':'services.'+r.WEB+'.variables.LA_JUNK.encryptedValue','type':'added'})
     return v
   with self.subTest(variant=variant):
    with self.assertRaises(ValueError): f.stage(Altered(),p,run)
 def test_no_echo_getpass_fallback(self):
  with patch.object(f.os,'open',return_value=5),patch.object(f.os,'isatty',return_value=True),patch.object(f.os,'close'),patch.object(f.getpass,'getpass',side_effect=lambda *a,**k: __import__('warnings').warn('sensitive',f.getpass.GetPassWarning)):
   with self.assertRaises(ValueError):f.prompt_master()
if __name__=='__main__':unittest.main()
