"""HTTP transport delta only; no period writer or database is substituted/proven."""
import os,sys,unittest
from pathlib import Path
from unittest.mock import patch,AsyncMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.responses import JSONResponse
from app import period_control_web as routes,period_control_startup as gate,receiving_api as api
PREFIX=routes.PREFIX
PERIOD='11111111-1111-4111-8111-111111111111'
class PeriodControlIngress(unittest.TestCase):
 def client(self):
  app=FastAPI();app.include_router(routes.router);return TestClient(app)
 def test_flags_never_activate_unsealed_contract_or_touch_session_transport(self):
  c=self.client()
  with patch.object(gate,'MODULE',None),patch.dict(os.environ,{'LAJUR_PERIOD_CONTROL_ENABLED':'1','LAJUR_PERIOD_CONTROL_POSTING':'1','LAJUR_POSTING_ENABLED':'1'}),patch.object(api,'proxy',new_callable=AsyncMock)as proxy,patch.object(api,'_bootstrap')as bootstrap:
   for suffix,method in[('/bootstrap','get'),('/periods','get'),('/periods/'+PERIOD,'get'),('/periods/'+PERIOD+'/preview','get'),('/periods/'+PERIOD+'/history','get'),('/commands','post')]:
    r=getattr(c,method)(PREFIX+suffix)
    self.assertEqual(r.status_code,503);self.assertEqual(r.json()['code'],'unavailable');self.assertEqual(r.headers['cache-control'],'no-store')
   proxy.assert_not_called();bootstrap.assert_not_called()
 def test_malformed_period_identifier_is_rejected_before_transport(self):
  with patch.object(api,'proxy',new_callable=AsyncMock)as proxy:
   self.assertEqual(self.client().get(PREFIX+'/periods/not-an-id').status_code,422);proxy.assert_not_called()
 def test_when_reviewed_gate_ready_routes_delegate_exact_existing_profile(self):
  # Mock only the leaf transport; this is explicitly not auth/SQL/commit proof.
  proxy=AsyncMock(return_value=JSONResponse({'code':'unavailable'},503))
  with patch.object(gate,'compiled_contract',return_value=True),patch.object(api,'proxy',proxy):
   c=self.client();self.assertEqual(c.get(PREFIX+'/periods/'+PERIOD+'/history').status_code,503)
   args=proxy.call_args.args;self.assertEqual(args[1],'/periods/'+PERIOD+'/history');self.assertIs(args[2],api.PERIOD_CONTROL)
 def test_post_is_not_enabled_by_read_flag(self):
  with patch.dict(os.environ,{'LAJUR_POSTING_ENABLED':'1','LAJUR_PERIOD_CONTROL_ENABLED':'1','LAJUR_PERIOD_CONTROL_POSTING':'0'}):self.assertFalse(api.writable(api.PERIOD_CONTROL))
if __name__=='__main__':unittest.main()
