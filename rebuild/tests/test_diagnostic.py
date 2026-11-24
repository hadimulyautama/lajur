"""Synthetic diagnostics only: no real Railway write or credentials."""
import os
from pathlib import Path
import subprocess
import sys
import types
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import orchestrate_release as m


class Client:
    def __init__(self): self.calls=[]
    def call(self,names,args):
        self.calls.append((names,args))
        if 'get-status' in names:
            return {'project':{'id':m.PROJECT},'environment':{'id':m.ENVIRONMENT,'name':'accounting','stagedChanges':None},
                'pendingWork':[],'services':[
                    {'id':m.WEB,'name':'lajur-beta','latestDeployment':{'id':m.WEB_DEPLOYMENT,'status':'SUCCESS'},'volumes':[]},
                    {'id':m.DB,'name':'lajur-postgres-beta','latestDeployment':{'id':m.PG_DEPLOYMENT,'status':'SUCCESS'},
                     'volumes':[{'id':m.VOLUME,'mountPath':'/var/lib/postgresql'}]}]}
        if 'get-staged-changes' in names:
            return {'environment':{'id':m.ENVIRONMENT},'staged':None,'resources':[],'sharedVariables':[]}
        raise AssertionError('Unexpected network action')


class Runner:
    def __init__(self,fail=None): self.calls=[]; self.fail=fail
    def __call__(self,args,**kwargs):
        self.calls.append(args)
        if args[:2]==['railway','run']:
            return types.SimpleNamespace(returncode=0,stdout=(m.PRIVATE_HOST+'\n').encode())
        if 'genpkey' in args:
            if self.fail=='tls': return types.SimpleNamespace(returncode=1,stdout=b'')
            return types.SimpleNamespace(returncode=0,stdout=b'-----BEGIN PRIVATE KEY----- synthetic')
        if 'req' in args: return types.SimpleNamespace(returncode=0,stdout=b'-----BEGIN CERTIFICATE----- synthetic')
        if args[:3]==['railway','environment','edit']:
            if self.fail=='timeout': raise subprocess.TimeoutExpired(args,1)
            if self.fail=='reject': return types.SimpleNamespace(returncode=1,stdout=b'')
            if self.fail=='receipt': return types.SimpleNamespace(returncode=0,stdout=b'not json')
            return types.SimpleNamespace(returncode=0,stdout=('{"staged":true,"committed":false,"environmentId":"'+m.ENVIRONMENT+'","environmentName":"accounting"}').encode())
        raise AssertionError('Unexpected process')


class DiagnosticTests(unittest.TestCase):
    def status(self):
        c=Client()
        return m.read_scope(c,m.PRIVATE_HOST)

    def test_preflight_is_read_only_and_does_not_prompt(self):
        c=Client();r=Runner()
        with patch.object(m,'prompt_credentials',side_effect=AssertionError('prompted')):
            self.assertTrue(m.run_preflight(c,run=r))
        self.assertTrue(all(args[:3]!=['railway','environment','edit'] for args in r.calls))
        self.assertEqual(len(c.calls),2)

    def test_invalid_inputs_never_reach_tls_or_api(self):
        for master,a,b,category in [
            ('m'*23,'a'*24,'b'*24,'KEY_INVALID'),
            ('m'*24,'a'*15,'b'*24,'TESTER_INVALID'),
            ('m'*24,'a'*24,'a'*24,'DUPLICATE')]:
            runner=Runner()
            with self.assertRaises(m.SafeFailure) as caught:
                m.stage_database(self.status(),'a'*40,m.PRIVATE_HOST,master,a,b,run=runner)
            self.assertEqual((caught.exception.stage,caught.exception.category),('INPUT',category))
            self.assertEqual(runner.calls,[])

    def test_unreachable_release_commit_stops_before_secret_prompt(self):
        client=types.SimpleNamespace(close=lambda:None)
        def git(args,**kwargs):
            if 'rev-parse' in args: return types.SimpleNamespace(returncode=0,stdout=('a'*40+'\n').encode())
            if 'merge-base' in args: return types.SimpleNamespace(returncode=1,stdout=b'')
            return types.SimpleNamespace(returncode=0,stdout=b'')
        with patch('sys.argv',['orchestrate_release.py','--commit','a'*40,'--receipt-fd','3']), \
             patch.object(m.os,'fstat'), patch.object(m.fcntl,'fcntl',return_value=os.O_WRONLY), \
             patch.object(m,'RailwayMCP',return_value=client), patch.object(m.subprocess,'run',side_effect=git), \
             patch.object(m,'prompt_credentials') as prompt:
            with self.assertRaises(ValueError): m.main()
            prompt.assert_not_called()

    def test_safe_error_categories(self):
        for injected,stage,category in [('tls','TLS','REJECTED'),('timeout','CLI_STAGE','TIMEOUT'),
                                        ('reject','CLI_STAGE','REJECTED'),('receipt','RECEIPT','REJECTED')]:
            with self.assertRaises(m.SafeFailure) as caught:
                m.stage_database(self.status(),'a'*40,m.PRIVATE_HOST,'m'*24,'a'*24,'b'*24,run=Runner(injected))
            self.assertEqual((caught.exception.stage,caught.exception.category),(stage,category))
            self.assertNotIn('synthetic',str(caught.exception))


if __name__=='__main__': unittest.main()
