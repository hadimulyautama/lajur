"""Controller contracts with scoped API doubles; no SQL, browser or services."""
import unittest,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from contextlib import contextmanager,ExitStack
from copy import deepcopy
from unittest.mock import Mock,patch
from uuid import uuid4
import psycopg
from fastapi import HTTPException
from fastapi.responses import HTMLResponse,JSONResponse
from starlette.datastructures import FormData,QueryParams
from app import pengadaan67_web as route,pengadaan67 as domain
from test_pengadaan67_ui import Fields,fixture,record,snapshot


class ProcurementRoutes(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack();self.addCleanup(self.stack.close);self.request=Mock(cookies={'lajur_csrf':'csrf'},query_params=QueryParams());self.active=(uuid4(),uuid4());self.conn=Mock();self.contexts=[]
        @contextmanager
        def principal(active,read_snapshot=False):
            self.assertEqual(active,self.active);self.contexts.append(read_snapshot);yield self.conn
        self.stack.enter_context(patch.object(route.web,'_principal',side_effect=principal))
        self.stack.enter_context(patch.object(route,'active_session',return_value=self.active))
        self.stack.enter_context(patch.object(route.gate,'enabled',return_value=True))
        self.authorize=self.stack.enter_context(patch.object(route,'authorize'))
        self.stack.enter_context(patch.object(route.spec,'installed',return_value=True))
        self.stack.enter_context(patch.object(route.gate,'ready',return_value=True))
        self.stack.enter_context(patch.object(route.shared,'bind_verified'))
        self.stack.enter_context(patch.object(route.web,'_page',side_effect=lambda title,body,active:HTMLResponse(body)))
        self.stack.enter_context(patch.object(route,'checked_json',side_effect=lambda request,active,result,status_code=200:JSONResponse(result,status_code)))
        self.values,self.options=fixture(mode='belum_termasuk');self.r=record(self.values);self.ident=self.r['id']
        self.get=self.stack.enter_context(patch.object(domain,'get',return_value=self.r))
        self.options_api=self.stack.enter_context(patch.object(domain,'options',return_value=self.options))
        self.store=self.stack.enter_context(patch.object(domain,'store',return_value=uuid4()))
        self.known=self.stack.enter_context(patch.object(domain,'known_request',return_value=None))
    def submitted(self,values=None,action='simpan'):
        values=values or self.values
        return Fields(route.view.editor(self.ident,values,self.options)).submit(action)
    def test_save_calls_only_shared_document_api_and_redirects_once(self):
        response=route.save(self.request,self.ident,self.submitted())
        self.assertEqual(response.status_code,303);self.assertEqual(response.headers['location'],domain.DETAIL+str(self.ident));self.authorize.assert_called_once();self.store.assert_called_once()
        self.assertEqual(self.contexts,[True,False]);self.assertEqual(self.store.call_args.kwargs['action'],'buat');self.conn.execute.assert_not_called()
    def test_confirmed_receipt_skips_second_writer_and_uses_canonical_payload(self):
        self.known.return_value=self.ident;response=route.save(self.request,self.ident,self.submitted())
        self.assertEqual(response.status_code,303);self.store.assert_not_called();payload=self.known.call_args.args[3]
        self.assertEqual(payload['tanggal'],'2026-12-08');self.assertEqual(payload['tujuan'],'stok');self.assertNotIn('_pratinjau',payload)
    def test_matching_fingerprint_is_preserved_in_exact_receipt_payload(self):
        self.values['fingerprint']='a'*64;route.save(self.request,self.ident,self.submitted())
        self.assertEqual(self.known.call_args.args[3]['_pratinjau'],'a'*64)
    def test_write_error_rerenders_exact_input_and_request_without_option_reads(self):
        self.store.side_effect=psycopg.OperationalError('connection lost');self.values['fingerprint']='b'*64
        sent=self.submitted();response=route.save(self.request,self.ident,sent);body=response.body.decode();parsed=domain.parse(Fields(body).submit())
        self.assertEqual(response.status_code,503);self.assertEqual(parsed,domain.parse(sent));self.options_api.assert_not_called();self.assertNotIn('fetch(',body)
    def test_invalid_amount_is_retained_before_any_write(self):
        self.values['raw']['item'][0]['harga']='angka salah';response=route.save(self.request,self.ident,self.submitted())
        self.assertEqual(response.status_code,422);self.store.assert_not_called();parsed=domain.parse(Fields(response.body.decode()).submit());self.assertEqual(parsed['raw']['item'][0]['harga'],'angka salah')
    def test_nojs_product_selection_reads_choices_and_does_not_write(self):
        choice=self.options['produk']['items'][0]
        with patch.object(domain,'choices',return_value=dict(items=[choice],more=False,page=1)):
            response=route.save(self.request,self.ident,self.submitted(action='pilih_produk.0'))
        self.assertEqual(response.status_code,200);self.store.assert_not_called();self.known.assert_not_called();self.assertTrue(all(self.contexts))
        parsed=domain.parse(Fields(response.body.decode()).submit());self.assertEqual(parsed['raw']['item'][0]['produk_revisi'],choice['revision'])
    def test_nojs_tax_mode_apply_can_clear_hidden_tax_version_without_writing(self):
        self.values['raw']['item'][0]['mode_pajak']='belum_ditetapkan'
        with patch.object(domain,'choices')as lookup:
            response=route.save(self.request,self.ident,self.submitted(action='pilih_pajak.0'))
        parsed=domain.parse(Fields(response.body.decode()).submit());row=parsed['raw']['item'][0]
        self.assertEqual(row['mode_pajak'],'belum_ditetapkan');self.assertEqual(row['pajak_id'],'');self.assertEqual(row['versi_pajak'],'');lookup.assert_not_called();self.store.assert_not_called()
    def test_schema_readiness_fail_closed_before_writer(self):
        with patch.object(route.gate,'ready',return_value=False):
            with self.assertRaises(HTTPException)as exc:route.save(self.request,self.ident,self.submitted())
        self.assertEqual(exc.exception.status_code,503);self.store.assert_not_called()
    def test_authorization_failure_prevents_all_domain_access(self):
        self.authorize.side_effect=HTTPException(403,'wrong company')
        with self.assertRaises(HTTPException):route.save(self.request,self.ident,self.submitted())
        self.get.assert_not_called();self.store.assert_not_called();self.assertEqual(self.contexts,[])
    def test_preview_is_read_only_and_returns_outer_fingerprint(self):
        expected=snapshot(self.values)
        with patch.object(domain,'preview',return_value=(expected,'c'*64))as preview:
            response=route.preview(self.request,self.ident,self.submitted())
        self.assertEqual(response.status_code,200);self.assertIn(b'"fingerprint":"'+b'c'*64+b'"',response.body);preview.assert_called_once();self.store.assert_not_called();self.assertEqual(self.contexts,[True])
    def test_action_retry_uses_immutable_requested_revision(self):
        self.values.update(revisi='1',aksi='hapus');current=deepcopy(self.r);current.update(revisi=2,status='dihapus');self.get.return_value=current
        envelope=FormData([(key,self.values[key])for key in domain.CONTROL]);self.known.return_value=self.ident
        with patch.object(domain,'get_revision',return_value=self.r)as revision:
            response=route.action_save(self.request,self.ident,'hapus',envelope)
        self.assertEqual(response.status_code,303);revision.assert_called_once_with(self.conn,self.ident,1);self.store.assert_not_called();payload=self.known.call_args.args[3];self.assertEqual(payload['item'][0]['id'],self.r['snapshot']['isian']['item'][0]['id'])
    def test_action_rejects_duplicate_or_noncanonical_revision(self):
        self.values.update(revisi='01',aksi='hapus');pairs=[(key,self.values[key])for key in domain.CONTROL]
        for data in(FormData(pairs),FormData([*pairs,('alasan','duplicate')])):
            with self.assertRaises(HTTPException)as exc:route.action_save(self.request,self.ident,'hapus',data)
            self.assertEqual(exc.exception.status_code,422)
        self.store.assert_not_called()
    def test_conversion_recovery_reuses_preloaded_source_without_second_lookup(self):
        source=deepcopy(self.r);source['status']='disetujui';v=domain.initial(self.active[1],'csrf','pesanan');v.update(sumber=str(source['versi']));v['raw']=dict(tujuan='stok',tanggal='08-12-2026',referensi='Source retry')
        sent=Fields(route.view.conversion(source,self.ident,v)).submit();self.get.return_value=None;self.store.side_effect=psycopg.OperationalError('lost response')
        with patch.object(domain,'by_version',return_value=source)as lookup:
            response=route.save(self.request,self.ident,sent)
        self.assertEqual(response.status_code,503);lookup.assert_called_once();self.assertEqual(domain.parse(Fields(response.body.decode()).submit()),v)
    def test_status_links_only_goods_scoped_receipt(self):
        with patch.object(domain,'request_status',return_value=self.ident):response=route.status(self.request,uuid4())
        self.assertIn((domain.DETAIL+str(self.ident)).encode(),response.body);self.store.assert_not_called()
    def test_listing_provides_fixed_filter_and_skeleton_before_data_loader(self):
        self.request.query_params=QueryParams('tab=penawaran&q=Gabah')
        with patch.object(route.web,'_stream_page',side_effect=lambda title,active,request,load,skeleton,**kw:dict(load=load,skeleton=skeleton,**kw)),patch.object(domain,'listing')as listing:
            result=route.listing(self.request,tab='penawaran',q='Gabah',native='1');listing.assert_not_called()
        self.assertIn('name="q"',result['fixed']);self.assertIn('Memuat daftar',result['skeleton']);self.assertEqual(self.contexts,[])
    def test_root_without_selected_company_is_controlled_before_rendering(self):
        choices=[dict(id='inventory',read=True,href='/pembelian?tab=penawaran',label='Barang Persediaan',description='Fixture')]
        with patch.object(route.web,'_session',return_value=(self.active[0],None)),patch('app.purchase_entry221.options',return_value=choices):
            with self.assertRaises(HTTPException)as exc:route.listing(self.request)
        self.assertEqual(exc.exception.status_code,403);self.assertEqual(exc.exception.detail,'Perusahaan tidak tersedia.')
        self.store.assert_not_called();self.assertEqual(self.contexts,[])
    def test_root_opens_first_available_category_instead_of_cards(self):
        for choices in([dict(id='inventory',read=True,href='/pembelian?tab=penawaran'),dict(id='fixed_asset',read=True,href='/pembelian-aset')],[dict(id='fixed_asset',read=True,href='/pembelian-aset')]):
            with patch.object(route.web,'_session',return_value=(uuid4(),uuid4())),patch('app.purchase_entry221.options',return_value=choices):response=route.listing(self.request)
            self.assertEqual(response.status_code,303);self.assertEqual(response.headers['location'],choices[0]['href'])
    def test_goods_scoped_missing_document_returns404(self):
        self.get.return_value=None
        with self.assertRaises(HTTPException)as exc:route.detail(self.request,self.ident)
        self.assertEqual(exc.exception.status_code,404);self.store.assert_not_called()
    def test_duplicate_refreshes_master_metadata_without_mutating_source_or_price(self):
        original=deepcopy(self.r['snapshot']);self.options['produk']['items'][0].update(name='Nama produk baru',revision='9');tax=self.options['pajak']['items'][0];tax['version']=str(uuid4())
        response=route.duplicate(self.request,self.ident);parsed=domain.parse(Fields(response.body.decode()).submit());row=parsed['raw']['item'][0]
        self.assertEqual(row['produk_revisi'],'9');self.assertEqual(row['nama'],'Nama produk baru');self.assertEqual(row['satuan'],'karung');self.assertEqual(row['harga'],'250000');self.assertEqual(row['versi_pajak'],tax['version']);self.assertEqual(self.r['snapshot'],original)
        self.assertNotEqual(row['id'],original['isian']['item'][0]['id']);self.store.assert_not_called();self.options_api.assert_called_once()
    def test_duplicate_invalid_unit_clears_unit_and_price_with_notice(self):
        self.options['produk']['items'][0]['units']=[dict(code='kg',label='kg',rs='1',rd='1')]
        response=route.duplicate(self.request,self.ident);body=response.body.decode();row=domain.parse(Fields(body).submit())['raw']['item'][0]
        self.assertEqual(row['satuan'],'');self.assertEqual(row['harga'],'');self.assertIn('Satuan sumber tidak lagi tersedia',body);self.store.assert_not_called()
    def test_duplicate_missing_tax_version_never_reuses_source_version(self):
        self.options['pajak']['items']=[]
        response=route.duplicate(self.request,self.ident);body=response.body.decode();row=domain.parse(Fields(body).submit())['raw']['item'][0]
        self.assertEqual(row['versi_pajak'],'');self.assertEqual(row['mode_pajak'],'belum_termasuk');self.assertIn('pilih pajak yang sah',body);self.store.assert_not_called()
    def test_invalid_date_does_not_resolve_catalogue_for_today(self):
        self.values['raw']['tanggal']='tanggal salah';self.options_api.side_effect=domain.Invalid('tanggal','Periksa tanggal')
        response=route.render_editor(self.request,self.active,self.ident,self.values,error='Tanggal salah',field='tanggal')
        self.options_api.assert_called_once();self.assertEqual(self.options_api.call_args.args[1]['raw']['tanggal'],'tanggal salah');self.assertEqual(dict(Fields(response.body.decode()).values)['tanggal'],'tanggal salah')
    def test_detail_has_one_fixed_navigation_after_data_is_appended(self):
        with patch.object(domain,'history',return_value=[]),patch.object(route.web,'_stream_page',side_effect=lambda title,active,request,load,skeleton,**kw:HTMLResponse(kw['fixed']+load())):
            response=route.detail(self.request,self.ident)
        self.assertEqual(response.body.decode().count('class="page-sections"'),1)


if __name__=='__main__':unittest.main()
