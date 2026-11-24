import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from unittest.mock import patch
import web_release_gate as w
import orchestrate_release as r
class GateTests(unittest.TestCase):
 def setUp(self):
  self.master='x'*40; self.receipt=r.signed_receipt(self.master,w.WEB_SHA,r.PRIVATE_HOST,'-----BEGIN CERTIFICATE-----\\nfixture\\n-----END CERTIFICATE-----','p1'); self.restart='fresh-id'
  self.status={'project':{'id':r.PROJECT},'environment':{'id':r.ENVIRONMENT,'name':'accounting','stagedChanges':None},'pendingWork':[],'services':[{'id':r.DB,'latestDeployment':{'id':self.restart,'status':'SUCCESS'},'volumes':[{'id':r.VOLUME,'mountPath':'/var/lib/postgresql'}]},{'id':r.WEB}]}
  self.config={'service':{'id':r.DB},'environment':{'id':r.ENVIRONMENT},'staged':None,'config':{'source':{'repo':r.REPO,'branch':w.DB_BRANCH,'commitSha':w.DB_SHA},'build':{'dockerfilePath':'rebuild/Dockerfile.pg-runtime'},'deploy':{'startCommand':'/usr/local/bin/lajur-pg-start'}},'variableNames':[w.ACTION]}
  self.logs={'deploymentId':self.restart,'status':'SUCCESS','deploy':[{'message':x} for x in ['STAGE scope_ready','STAGE tls_verified','STAGE existing_installation_verified','STAGE installation_complete','database system is ready to accept connections']]}
 def test_valid_receipt_and_new_restart(self):
  p=w.web_patch(self.master,self.receipt,self.status,self.config,self.logs,self.restart);self.assertEqual(p['services'][r.WEB]['source']['commitSha'],w.WEB_SHA)
 def test_bad_mac_and_old_restart_rejected(self):
  self.receipt['mac']='bad'
  with self.assertRaises(ValueError): w.web_patch(self.master,self.receipt,self.status,self.config,self.logs,self.restart)
  self.receipt=r.signed_receipt(self.master,w.WEB_SHA,r.PRIVATE_HOST,'fixture','p1')
  with self.assertRaises(ValueError): w.web_patch(self.master,self.receipt,self.status,self.config,self.logs,w.INITIAL)
 def test_wrong_source_or_removed_marker_rejected(self):
  self.config['config']['source']['commitSha']='bad'
  with self.assertRaises(ValueError): w.web_patch(self.master,self.receipt,self.status,self.config,self.logs,self.restart)
  self.config['config']['source']['commitSha']=w.DB_SHA; self.logs['deploy']=[]
  with self.assertRaises(ValueError): w.web_patch(self.master,self.receipt,self.status,self.config,self.logs,self.restart)
 def test_redacted_cleanup_and_bad_types(self):
  changes=[{'path':'services.'+r.DB+'.variables.'+n,'type':'removed'} for n in w.REMOVE]+[{'path':'services.'+r.DB+'.variables.'+w.ACTION,'type':'updated','to':'[redacted]'}]
  staged={'environment':{'id':r.ENVIRONMENT},'destructive':False,'sharedVariables':[],'privateNetworkDisabled':None,'staged':{'status':'STAGED','patchId':'p'},'resources':[{'id':r.DB,'kind':'service','action':'update','changes':changes}]}
  self.assertEqual(w.check_cleanup_readback(staged,w.cleanup_patch()),'p'); changes[0]['type']='updated'
  with self.assertRaises(ValueError):w.check_cleanup_readback(staged,w.cleanup_patch())
if __name__=='__main__':unittest.main()
