"""Authenticated React shell, no database or business writes."""
import os,sys,unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI,HTTPException
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
from app import receiving_web as shell
class ReceivingShell(unittest.TestCase):
 def setUp(self):
  self.env=patch.dict(os.environ,LAJUR_RECEIVING_ENABLED='1');self.env.start();self.addCleanup(self.env.stop)
  self.auth=patch.object(shell.web,'_session',return_value=(uuid4(),uuid4(),'public-fixture')).start();self.addCleanup(patch.stopall)
  self.assets=patch.object(shell.frontend_assets,'receiving_markup',return_value='<script type="module" src="/static/lajur/assets/receiving.js"></script>').start()
  self.page=patch.object(shell.web,'_page',side_effect=lambda title,body,active,**kw:HTMLResponse(body)).start()
  app=FastAPI();app.include_router(shell.router);self.client=TestClient(app)
 def test_shell_has_loading_frame_without_business_data_or_second_header(self):
  response=self.client.get(shell.BASE)
  self.assertEqual(response.status_code,200);self.assertIn('id="lajur-receiving"',response.text);self.assertIn('role="status"',response.text)
  self.assertTrue(self.page.call_args.kwargs['frontend_header'])
  self.assertEqual(response.headers['cache-control'],'no-store')
 def test_frontend_paths_can_be_opened_directly(self):
  for suffix in ['orders','new/'+str(uuid4()),str(uuid4()),str(uuid4())+'/edit']:
   with self.subTest(suffix=suffix):self.assertEqual(self.client.get(shell.BASE+'/'+suffix).status_code,200)
 def test_disabled_feature_is_not_an_auth_or_business_entrypoint(self):
  with patch.dict(os.environ,LAJUR_RECEIVING_ENABLED='0'):
   self.assertEqual(self.client.get(shell.BASE).status_code,404)
  self.auth.assert_not_called();self.page.assert_not_called()
 def test_missing_artifact_or_auth_never_renders_half_enabled_shell(self):
  self.assets.return_value='';self.assertEqual(self.client.get(shell.BASE).status_code,503);self.page.assert_not_called()
  self.auth.side_effect=HTTPException(401,'Sign in')
  self.assertEqual(self.client.get(shell.BASE).status_code,401);self.page.assert_not_called()
 def test_unknown_frontend_route_is_rejected_before_session_lookup(self):
  self.assertEqual(self.client.get(shell.BASE+'/unknown/path').status_code,404);self.auth.assert_not_called()
