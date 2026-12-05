"""Tests use synthetic values and a fake Railway CLI; no network or staging."""
import contextlib
import copy
import importlib.util
import io
import json
from pathlib import Path
import types
import time
import subprocess
import shutil
import unittest

path=Path(__file__).resolve().parents[1]/'tools'/'stage_config.py'
spec=importlib.util.spec_from_file_location('stage_config',path)
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def status():
    return {'observedAt':time.time(),'project':{'id':module.PROJECT},'environment':{'id':module.ENVIRONMENT,'name':'accounting','stagedChanges':None},
        'pendingWork':[],'services':[
          {'id':module.WEB,'name':'lajur-beta','latestDeployment':{'id':module.WEB_DEPLOYMENT,'status':'SUCCESS'},'volumes':[]},
          {'id':module.DB,'name':'lajur-postgres-beta','latestDeployment':{'id':module.PG_DEPLOYMENT,'status':'SUCCESS'},
           'privateDomain':'fixture.railway.internal','volumes':[{'id':module.VOLUME,'mountPath':'/var/lib/postgresql'}]}]}


class Fake:
    def __init__(self): self.calls=[]
    def __call__(self,args,**kwargs):
        self.calls.append((args,kwargs))
        if 'genpkey' in args: out=b'-----BEGIN PRIVATE KEY----- fixture'
        elif 'req' in args: out=b'-----BEGIN CERTIFICATE----- fixture'
        elif 'railway' in args: out=json.dumps({'staged':True,'committed':False,'environmentId':module.ENVIRONMENT,'environmentName':'accounting'}).encode()
        else: raise AssertionError('Unexpected command')
        return types.SimpleNamespace(returncode=0,stdout=out)


class StageTests(unittest.TestCase):
    def test_stage_scope_sealing_and_no_output(self):
        fake=Fake()
        with contextlib.redirect_stdout(io.StringIO()) as capture:
            self.assertTrue(module.stage(status(),'fixture.railway.internal','a'*24,'b'*24,run=fake))
        self.assertEqual(capture.getvalue(),'')
        args,kw=fake.calls[-1]
        self.assertIn('--stage',args)
        self.assertEqual(args[args.index('--project')+1],module.PROJECT)
        self.assertEqual(args[args.index('--environment')+1],module.ENVIRONMENT)
        patch=json.loads(kw['input'])
        self.assertEqual(set(patch['services']),{module.WEB,module.DB})
        db=patch['services'][module.DB]['variables']
        web=patch['services'][module.WEB]['variables']
        for key in ('LAJUR_PG_KEY_PEM','LAJUR_PILOT_IDENTITY_PASSWORD','LAJUR_PILOT_A_LOGIN_PASSWORD','LAJUR_PILOT_B_LOGIN_PASSWORD'):
            self.assertIs(db[key]['isSealed'],True)
        for key in ('LAJUR_DB_PASSWORD','LAJUR_CSRF_SECRET','LAJUR_ROLE_PASSWORDS_JSON'):
            self.assertIs(web[key]['isSealed'],True)
        self.assertEqual(db['LAJUR_PILOT_IDENTITY_PASSWORD']['value'],web['LAJUR_DB_PASSWORD']['value'])
        self.assertNotIn('volumes',patch)

    def test_rejects_other_pending_and_wrong_target_before_secret_generation(self):
        for change in ('pending','volume','deployment','service','project','host','stale'):
            x=copy.deepcopy(status())
            if change=='pending': x['pendingWork']=[{'id':'another'}]
            if change=='volume': x['services'][1]['volumes'][0]['id']='other'
            if change=='deployment': x['services'][1]['latestDeployment']['id']='other'
            if change=='service': x['services'][0]['id']='other'
            if change=='project': x['project']['id']='other'
            if change=='host': x['services'][1]['privateDomain']='wrong.railway.internal'
            if change=='stale': x['observedAt']-=60
            fake=Fake()
            with self.assertRaises(ValueError):
                module.stage(x,'fixture.railway.internal','a'*24,'b'*24,run=fake)
            self.assertEqual(fake.calls,[])

    def test_real_generated_certificate_matches_key_and_hostname(self):
        key,cert=module.generate_tls('fixture.railway.internal')
        openssl=shutil.which('openssl')
        self.assertIsNotNone(openssl,'OpenSSL with certificate hostname checking is required')
        check=subprocess.run([openssl,'x509','-noout','-checkhost','fixture.railway.internal'],
                             input=cert.encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
        self.assertEqual(check.returncode,0)
        self.assertIn(b'does match',check.stdout)
        pubkey=subprocess.run([openssl,'pkey','-pubout'],input=key.encode(),
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
        certkey=subprocess.run([openssl,'x509','-pubkey','-noout'],input=cert.encode(),
                               stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout
        self.assertEqual(pubkey,certkey)

    def test_wrong_environment_receipt_is_rejected(self):
        fake=Fake()
        def wrong(args,**kwargs):
            result=fake(args,**kwargs)
            if 'railway' in args:
                result.stdout=json.dumps({'staged':True,'committed':False,'environmentId':'other','environmentName':'accounting'}).encode()
            return result
        with self.assertRaises(RuntimeError):
            module.stage(status(),'fixture.railway.internal','a'*24,'b'*24,run=wrong)

    def test_combined_cli_cannot_stage_before_sequencing_ready(self):
        from unittest.mock import patch
        with patch('sys.argv',['stage_config.py','--status-fd','0','--testers-fd','0',
                               '--private-host','fixture.railway.internal']):
            with self.assertRaises(RuntimeError): module.main()

    def test_bad_values_fail(self):
        with self.assertRaises(ValueError): module.generate_tls('public.example.com',run=Fake())
        with self.assertRaises(ValueError): module.create_patch('fixture.railway.internal','CERTIFICATE','PRIVATE KEY','a'*24,'a'*24)
        fake=Fake()
        def failing(args,**kwargs):
            result=fake(args,**kwargs)
            if 'railway' in args: result.stdout=json.dumps({'staged':False,'committed':True,'environmentId':module.ENVIRONMENT,'environmentName':'accounting'}).encode()
            return result
        with self.assertRaises(RuntimeError):
            module.stage(status(),'fixture.railway.internal','a'*24,'b'*24,run=failing)


if __name__=='__main__': unittest.main()
