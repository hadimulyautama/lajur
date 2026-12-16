"""Regression for real feature gates and nonposting server-side catalogue controls."""
import sys,os,unittest,copy
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parent)]
from unittest.mock import patch,Mock
from starlette.datastructures import FormData,QueryParams
from fastapi import HTTPException
from uuid import uuid4
from app import pengadaan67 as d,pengadaan67_ui as ui,pengadaan67_web as route,pembelian_web as legacy
from test_pengadaan67_ui import Fields,fixture
import test_pengadaan67_web as existing

class LookupState(unittest.TestCase):
 def values(self):
  v,o=fixture();return v,o
 def test_view_state_never_changes_the_canonical_writer_payload(self):
  v,o=self.values();before=d.canonical_payload(v);v['lookup']={'produk.0':{'q':'Gabah','page':'3'}}
  self.assertEqual(d.canonical_payload(v),before)
  parsed=d.parse(Fields(ui.editor(uuid4(),v,o)).submit());self.assertEqual(d.canonical_payload(parsed),before);self.assertEqual(parsed['lookup'],v['lookup'])
 def test_search_next_previous_reset_page_and_preserve_bad_business_input_and_nonce(self):
  v,o=self.values();v['raw']['item'][0]['harga']='salah';v['raw']['tanggal']='tanggal salah';v['lookup']={'produk.0':{'q':'Gabah','page':'2'}};v['aksi']='cari';before=copy.deepcopy(v)
  for direction,number in [('berikutnya','3'),('sebelumnya','1'),('cari','1')]:
   got=d.lookup_action(v,[('pilihan','produk.0'),('halaman',direction)])
   self.assertEqual(got['raw'],before['raw']);self.assertEqual(got['permintaan'],before['permintaan']);self.assertEqual(got['event'],before['event']);self.assertEqual(got['lookup']['produk.0'],{'q':'Gabah','page':number});self.assertEqual(got['aksi'],'simpan')
  self.assertEqual(v,before)
 def test_lookup_limits_and_unknown_targets_fail_without_rewriting_input(self):
  v,o=self.values()
  for state in ({'q':'x'*161,'page':'1'},{'q':'a','page':'0'},{'q':'a','page':'10001'},{'q':'a','page':'not-number'}):
   v['lookup']={'produk.0':state}
   with self.assertRaises(d.Invalid):d.lookup_action(v,[('pilihan','produk.0'),('halaman','cari')])
  for query in ([('pilihan','produk.1'),('halaman','cari')],[('pilihan','produk.0'),('pilihan','pemasok'),('halaman','cari')],[('pilihan','produk.0'),('halaman','reset')]):
   with self.assertRaises(d.Invalid):d.lookup_action(v,query)
 def test_tax_lookup_requires_exact_valid_date_not_today_fallback(self):
  v,o=self.values();v['raw']['tanggal']='salah'
  with self.assertRaises(d.Invalid):d.lookup_action(v,[('pilihan','pajak.0'),('halaman','cari')])
  got=d.lookup_action(v,[('pilihan','pemasok'),('halaman','cari')]);self.assertEqual(got['raw']['tanggal'],'salah')
 def test_native_controls_are_readonly_novalidate_and_selected_extra_keeps_twentieth(self):
  v,o=self.values();selected=o['produk']['items'][0];window=[dict(selected,value=str(uuid4()),label='Hasil '+str(i))for i in range(20)]
  o['produk_per_item']={v['raw']['item'][0]['id']:dict(items=window,selected_item=selected,page=2,more=True,q='Gabah')}
  body=ui.editor(uuid4(),v,o);fields=Fields(body)
  self.assertEqual(fields.buttons[0],('aksi','cari'));self.assertIn('formnovalidate hidden',body)
  self.assertIn('pilihan=produk.0&amp;halaman=berikutnya',body);self.assertIn('name="lookup.produk.0.q"',body)
  self.assertEqual(len(ui.choice_items(o['produk_per_item'][v['raw']['item'][0]['id']])),21)
  for item in window:self.assertIn('value="'+item['value']+'"',body)
  self.assertIn('pilihan tersimpan',body);self.assertNotIn('value="'+selected['value']+'" disabled',body)
 def test_uncertain_recovery_preserves_lookup_without_enabling_extra_actions(self):
  v,o=self.values();v['lookup']={'produk.0':{'q':'A & B','page':'3'}}
  parsed=d.parse(Fields(ui.editor(uuid4(),v,o,uncertain=True)).submit());self.assertEqual(parsed,v)
 def test_row_removal_drops_index_based_lookup_state(self):
  v,o=fixture(2);v['lookup']={'produk.1':{'q':'Gabah','page':'2'}};v['aksi']='hapus_baris.0'
  got=d.edit_rows(v);self.assertNotIn('lookup',got);self.assertEqual(got['raw']['item'][0]['id'],v['raw']['item'][1]['id'])

class ReadonlyController(unittest.TestCase):
 setUp=existing.ProcurementRoutes.setUp
 submitted=existing.ProcurementRoutes.submitted
 def test_server_search_and_paging_never_call_writer_or_receipt(self):
  self.request.query_params=QueryParams('pilihan=produk.0&halaman=berikutnya')
  sent=self.submitted(action='cari');before=d.parse(sent);response=route.save(self.request,self.ident,sent)
  self.assertEqual(response.status_code,200);self.store.assert_not_called();self.known.assert_not_called();self.assertTrue(all(self.contexts))
  value=d.parse(Fields(response.body.decode()).submit());self.assertEqual(value['raw'],before['raw']);self.assertEqual(value['permintaan'],self.values['permintaan']);self.assertEqual(value['lookup']['produk.0']['page'],'2')
 def test_invalid_lookup_rerenders_all_business_input_and_never_writes(self):
  self.values['lookup']={'produk.0':{'q':'x'*161,'page':'1'}};self.values['raw']['item'][0]['harga']='salah'
  self.request.query_params=QueryParams('pilihan=produk.0&halaman=cari')
  sent=self.submitted(action='cari');before=d.parse(sent);response=route.save(self.request,self.ident,sent)
  self.assertEqual(response.status_code,422);self.store.assert_not_called();self.known.assert_not_called()
  parsed=d.parse(Fields(response.body.decode()).submit());self.assertEqual(parsed['raw'],before['raw']);self.assertEqual(parsed['lookup'],self.values['lookup'])
 def test_repeated_native_lookup_uses_known_get_editor_and_resets_header_context(self):
  from app import header_navigasi as header
  self.request.query_params=QueryParams('pilihan=produk.0&halaman=berikutnya')
  captured=[];self.get.return_value=None
  def render(body,active,code=200):
   from fastapi.responses import HTMLResponse
   captured.append(header.logical_path());return HTMLResponse(body,status_code=code)
  original=('/pembelian/dokumen/'+str(self.ident)+'/simpan','POST','/pembelian/dokumen/'+str(self.ident))
  token=header._request.set(original)
  try:
   with patch.object(route,'response',side_effect=render):
    route.save(self.request,self.ident,self.submitted(action='cari'))
    self.assertEqual(captured[-1],'/pembelian/baru')
    self.get.return_value=self.r
    route.save(self.request,self.ident,self.submitted(action='cari'))
    self.assertEqual(captured[-1],'/pembelian/dokumen/'+str(self.ident)+'/ubah')
   self.assertEqual(header._request.get(),original)
  finally:header._request.reset(token)
  self.store.assert_not_called();self.known.assert_not_called()
 def test_lookup_transport_failure_preserves_input_without_uncertain_save_recovery(self):
  import psycopg
  self.request.query_params=QueryParams('pilihan=produk.0&halaman=cari')
  self.values['lookup']={'produk.0':{'q':'Gabah','page':'2'}}
  self.options_api.side_effect=psycopg.OperationalError('catalogue unavailable')
  sent=self.submitted(action='cari');response=route.save(self.request,self.ident,sent);body=response.body.decode()
  self.assertEqual(response.status_code,503);self.assertIn('dokumen belum disimpan',body)
  self.assertNotIn('Hasil simpan belum pasti',body);self.assertNotIn('data-uncertain="1"',body)
  parsed=d.parse(Fields(body).submit());self.assertEqual(parsed['raw'],d.parse(sent)['raw']);self.assertEqual(parsed['permintaan'],self.values['permintaan'])
  self.options_api.assert_called_once();self.store.assert_not_called();self.known.assert_not_called()
 def test_source_conversion_cannot_gain_lookup_controls(self):
  value=copy.deepcopy(self.values);value['sumber']=str(uuid4())
  with self.assertRaises(d.Invalid):d.parse(Fields(ui.editor(self.ident,value,self.options)).submit(action='cari'))

class ActualFeatureGate(unittest.TestCase):
 def test_assets_off_preserves_inventory_session_and_redirects_without_db_or_asset_session(self):
  flags={'LAJUR_ASET_TETAP_ENABLED':'0','LAJUR_POSTING_ENABLED':'1','LAJUR_PERSEDIAAN_ENABLED':'1','LAJUR_PRODUK_ENABLED':'1'}
  request=Mock()
  with patch.dict(os.environ,flags),patch.object(route.web,'_session',return_value=('actor','company'))as session,patch.object(route,'active_session')as asset,patch.object(route.web,'_principal')as database:
   result=route.listing(request)
  self.assertEqual(result.status_code,303);self.assertEqual(result.headers['location'],'/pembelian/tagihan');session.assert_called_once_with(request);asset.assert_not_called();database.assert_not_called()
 def test_assets_off_does_not_allow_signed_out_or_disabled_inventory(self):
  flags={'LAJUR_ASET_TETAP_ENABLED':'0','LAJUR_POSTING_ENABLED':'1','LAJUR_PERSEDIAAN_ENABLED':'1','LAJUR_PRODUK_ENABLED':'1'}
  with patch.dict(os.environ,flags),patch.object(route.web,'_session',side_effect=HTTPException(401,'login')):
   with self.assertRaises(HTTPException)as error:route.listing(Mock())
   self.assertEqual(error.exception.status_code,401)
  flags['LAJUR_PERSEDIAAN_ENABLED']='0'
  with patch.dict(os.environ,flags),patch.object(route.web,'_session')as session:
   with self.assertRaises(HTTPException)as error:route.listing(Mock())
   self.assertEqual(error.exception.status_code,404);session.assert_not_called()
 def test_assets_off_hides_commercial_and_report_links_but_keeps_invoice(self):
  with patch.dict(os.environ,{'LAJUR_ASET_TETAP_ENABLED':'0','LAJUR_POSTING_ENABLED':'1'}):
   body=route.view.nav('tagihan')
  self.assertNotIn('tab=penawaran',body);self.assertNotIn('tab=pemesanan',body);self.assertNotIn('/pembelian/utang',body);self.assertIn('Tagihan',body)
  from app.report_catalog_web import DESCRIPTORS
  self.assertEqual(next(row[4]for row in DESCRIPTORS if row[0]=='utang'),'/pembelian/utang')
 def test_assets_off_keeps_commercial_forms_and_writes_unavailable(self):
  with patch.dict(os.environ,{'LAJUR_ASET_TETAP_ENABLED':'0','LAJUR_POSTING_ENABLED':'1'}),patch.object(route.web,'_session')as session:
   with self.assertRaises(HTTPException)as error:route.active_session(Mock())
   self.assertEqual(error.exception.status_code,404);session.assert_not_called()

if __name__=='__main__':unittest.main()
