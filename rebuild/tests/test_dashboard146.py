"""New document ingress only; synthetic identity, no financial engine test."""
import json,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from unittest.mock import patch
from fastapi import HTTPException
from app import report_catalog_web,header_navigasi
import test_settings145 as settings_fixture
SESSION,A,C,OTHER=settings_fixture.SESSION,settings_fixture.A,settings_fixture.C,settings_fixture.OTHER
class Dashboard146(unittest.TestCase):
 def setUp(self):
    settings_fixture.Settings145.setUp(self)
    self.items=[]
    self.stack.enter_context(patch.object(report_catalog_web,'reports',side_effect=lambda request:self.items))
 def payload(self,response):
    return json.loads(response.text.split('<script id="lajur-dashboard-config" type="application/json">',1)[1].split('</script>',1)[0])
 def test_existing_shell_and_gated_full_snapshot_config(self):
    self.items=[dict(id='arus-kas',href='/laporan/arus-kas'),dict(id='kas-bank',href='/kas-bank'),dict(id='piutang',href='/penjualan/piutang'),dict(id='utang',href='/pembelian/utang')]
    r=self.client.get('/beranda');self.assertEqual(r.status_code,200)
    p=self.payload(r);self.assertTrue(p['cashAvailable'])
    self.assertEqual((p['actor'],p['company']),(str(A),str(C)))
    self.assertEqual(p['links']['cash'],'/kas-bank')
    self.assertEqual(r.headers['cache-control'],'no-store')
    self.assertEqual(len(self.sql),1);self.assertEqual(self.session.call_count,2)
    self.assertIn('<h1>Beranda</h1>',r.text);self.assertNotIn('Rp0',r.text)
    self.assertEqual(r.text.count(header_navigasi.SCRIPT),1)
 def test_disabled_sources_are_unavailable_not_zero(self):
    r=self.client.get('/beranda');p=self.payload(r)
    self.assertFalse(p['cashAvailable'])
    self.assertNotIn('cash',p['links']);self.assertNotIn('sales',p['links']);self.assertNotIn('purchases',p['links'])
    self.assertNotIn('Rp0',r.text)
 def test_missing_session_and_inactive_membership_refuse_document(self):
    self.session.side_effect=HTTPException(401,'Silakan masuk.')
    r=self.client.get('/beranda');self.assertEqual(r.status_code,401);self.assertNotIn('lajur-dashboard-config',r.text)
    self.session.side_effect=None;self.active=False
    r=self.client.get('/beranda');self.assertEqual(r.status_code,403);self.assertNotIn('lajur-dashboard-config',r.text)
 def test_company_switch_discards_document(self):
    self.session.side_effect=[SESSION,(A,OTHER,'changed')]
    r=self.client.get('/beranda');self.assertEqual(r.status_code,409);self.assertNotIn('lajur-dashboard-config',r.text)
 def test_only_get_no_query_or_mutation(self):
    self.assertEqual(self.client.post('/beranda').status_code,405)
    self.assertEqual(self.client.get('/beranda?company='+str(OTHER)).status_code,422)
    self.assertEqual(self.sql,[])
if __name__=='__main__':unittest.main()
