"""Offline tests for the scoped release orchestrator. No real Railway calls."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import time
import types
import warnings
from unittest.mock import patch
import unittest

tools=Path(__file__).resolve().parents[1]/'tools'
sys.path.insert(0,str(tools))
spec=importlib.util.spec_from_file_location('orchestrate_release',tools/'orchestrate_release.py')
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
COMMIT='a'*40
CERT='-----BEGIN CERTIFICATE----- fixture'
KEY='-----BEGIN PRIVATE KEY----- fixture'
MASTER='fixture-master-'+'x'*24


def status():
    return {'project':{'id':m.PROJECT},'environment':{'id':m.ENVIRONMENT,'name':'accounting','stagedChanges':None},
        'pendingWork':[],'services':[
          {'id':m.WEB,'name':'lajur-beta','latestDeployment':{'id':m.WEB_DEPLOYMENT,'status':'SUCCESS'},'volumes':[]},
          {'id':m.DB,'name':'lajur-postgres-beta','latestDeployment':{'id':m.PG_DEPLOYMENT,'status':'SUCCESS'},
           'volumes':[{'id':m.VOLUME,'mountPath':'/var/lib/postgresql'}]}]}


class Client:
    def __init__(self,foreign=False): self.foreign=foreign; self.calls=[]
    def call(self,names,args):
        self.calls.append((names,args))
        if 'get-status' in names: return copy.deepcopy(status())
        if 'get-staged-changes' in names:
            return {'environment':{'id':m.ENVIRONMENT},'staged':({'patchId':'other'} if self.foreign else None),
                    'resources':[],'sharedVariables':[]}
        raise AssertionError('unexpected MCP call')


class Runner:
    def __init__(self): self.calls=[]
    def __call__(self,args,**kwargs):
        self.calls.append((args,kwargs))
        if 'genpkey' in args: out=KEY.encode()
        elif 'req' in args: out=CERT.encode()
        elif args[:3]==['railway','environment','edit']:
            out=json.dumps({'staged':True,'committed':False,'environmentId':m.ENVIRONMENT,'environmentName':'accounting'}).encode()
        elif args[:2]==['railway','run']: out=(m.PRIVATE_HOST+'\n').encode()
        else: raise AssertionError('unexpected process')
        return types.SimpleNamespace(returncode=0,stdout=out)


class OrchestrationTests(unittest.TestCase):
    def test_status_uses_both_actual_reader_calls_and_stops_on_pending(self):
        c=Client()
        scope=m.read_scope(c,m.PRIVATE_HOST)
        self.assertEqual(scope['environment']['id'],m.ENVIRONMENT)
        self.assertEqual(len(c.calls),2)
        self.assertEqual(m.read_private_host(run=Runner()),m.PRIVATE_HOST)
        with self.assertRaises(ValueError): m.read_scope(Client(foreign=True),m.PRIVATE_HOST)

    def test_db_stage_excludes_web_and_seals_sensitive_values(self):
        scope=m.read_scope(Client(),m.PRIVATE_HOST)
        runner=Runner()
        cert=m.stage_database(scope,COMMIT,m.PRIVATE_HOST,MASTER,'a'*24,'b'*24,run=runner)
        self.assertEqual(cert,CERT)
        args,kwargs=runner.calls[-1]
        self.assertIn('--stage',args)
        patch=json.loads(kwargs['input'])
        self.assertEqual(set(patch['services']),{m.DB})
        service=patch['services'][m.DB]
        self.assertEqual(service['source']['commitSha'],COMMIT)
        self.assertEqual(service['configFile'],'/rebuild/railway-pg.json')
        self.assertTrue(service['variables']['LAJUR_PG_KEY_PEM']['isSealed'])
        self.assertTrue(service['variables']['LAJUR_PILOT_A_LOGIN_PASSWORD']['isSealed'])
        self.assertNotIn('volumes',patch)

    def test_credentials_require_controlling_tty(self):
        with patch.object(m.os,'open',side_effect=OSError('no tty')), patch.object(m.getpass,'getpass') as ask:
            with self.assertRaises(ValueError): m.prompt_credentials()
            ask.assert_not_called()
        with patch.object(m.os,'open',return_value=123), patch.object(m.os,'isatty',return_value=False), patch.object(m.os,'close'), patch.object(m.getpass,'getpass') as ask:
            with self.assertRaises(ValueError): m.prompt_credentials()
            ask.assert_not_called()

    def test_getpass_fallback_is_error_before_input(self):
        def fallback(*args,**kwargs):
            warnings.warn('fallback unavailable',m.getpass.GetPassWarning)
            raise AssertionError('fallback continued')
        with patch.object(m.os,'open',return_value=123), patch.object(m.os,'isatty',return_value=True), patch.object(m.os,'close'), patch.object(m.getpass,'getpass',side_effect=fallback):
            with self.assertRaises(ValueError): m.prompt_credentials()

    def test_hidden_prompts_return_only_to_caller(self):
        with patch.object(m.os,'open',return_value=123), patch.object(m.os,'isatty',return_value=True), patch.object(m.os,'close'), patch.object(m.getpass,'getpass',side_effect=['m'*30,'a'*24,'b'*24]):
            self.assertEqual(m.prompt_credentials(),('m'*30,'a'*24,'b'*24))

    def test_wrong_environment_receipt_fails(self):
        scope=m.read_scope(Client(),m.PRIVATE_HOST)
        fake=Runner()
        def wrong(args,**kwargs):
            result=fake(args,**kwargs)
            if args[:3]==['railway','environment','edit']:
                result.stdout=json.dumps({'staged':True,'committed':False,
                    'environmentId':'other','environmentName':'accounting'}).encode()
            return result
        with self.assertRaises(ValueError):
            m.stage_database(scope,COMMIT,m.PRIVATE_HOST,MASTER,'a'*24,'b'*24,run=wrong)

    def test_receipt_is_bound_and_web_patch_separate(self):
        receipt=m.signed_receipt(MASTER,COMMIT,m.PRIVATE_HOST,CERT,'patch-example')
        web=m.build_web_patch(MASTER,receipt)
        self.assertEqual(set(web['services']),{m.WEB})
        service=web['services'][m.WEB]
        self.assertEqual(service['source']['commitSha'],COMMIT)
        self.assertEqual(service['deploy']['healthcheckPath'],'/health')
        db=m.build_db_patch(COMMIT,m.PRIVATE_HOST,CERT,KEY,MASTER,'a'*24,'b'*24)
        self.assertEqual(db['services'][m.DB]['variables']['LAJUR_PILOT_IDENTITY_PASSWORD']['value'],
                         service['variables']['LAJUR_DB_PASSWORD']['value'])
        for field in ('environmentId','serviceId','volumeId','commit','certificate','patchId'):
            changed=dict(receipt); changed[field]='incorrect'
            with self.assertRaises(ValueError): m.build_web_patch(MASTER,changed)
        with self.assertRaises(ValueError): m.build_web_patch('wrong-master-'+'x'*24,receipt)


if __name__=='__main__': unittest.main()
