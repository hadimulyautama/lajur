"""Typed settlement HTTP regressions with synthetic models, never a database."""
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock,MagicMock
from uuid import UUID
import json,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI,HTTPException
from fastapi.responses import HTMLResponse,JSONResponse
from fastapi.testclient import TestClient
from starlette.datastructures import FormData
from app import tagihan47_aksi_web as routes,tagihan47_aksi_read as reads

ROOT=UUID('10000000-0000-0000-0000-000000000071');PARENT=UUID('10000000-0000-0000-0000-000000000072')
ACTOR=UUID('10000000-0000-0000-0000-000000000073');COMPANY=UUID('10000000-0000-0000-0000-000000000074')
KEY=UUID('10000000-0000-0000-0000-000000000075');FUND=UUID('10000000-0000-0000-0000-000000000076')
VERSION=UUID('10000000-0000-0000-0000-000000000077');ITEM=UUID('10000000-0000-0000-0000-000000000078')
ACTIVE=(ACTOR,COMPANY,'hash');FP='a'*64


def payload(kind,rev='0'):
    values=dict(csrf='token',company=str(COMPANY),permintaan=str(KEY),revisi=rev,fingerprint=FP,aksi='simpan',tanggal='06-12-2026')
    if kind in('penerimaan','uang_muka'):
        values.update(rekening='1101',jumlah='30',referensi='Receipt <safe>',**{'alokasi.0.item':str(ITEM),'alokasi.0.jumlah':'30'})
        if kind=='uang_muka':values.update(pesanan=str(PARENT),order_revisi='1',akun_uang_muka='2106')
    elif kind=='alokasi':values.update(referensi='DP',sumber_dana=str(FUND),versi_dana=str(VERSION),**{'alokasi.0.item':str(ITEM),'alokasi.0.jumlah':'30'})
    elif kind=='retur':values.update(alasan='Barang kembali',akun_kredit='2106',referensi_pajak='',tanggal_pajak='',**{'item.0.sumber':str(FUND),'item.0.jumlah':'1','item.0.gudang':str(PARENT),'item.0.kondisi':'layak_jual'})
    else:values.update(rekening='1101',jumlah='30',referensi='Refund',sumber=str(FUND),versi=str(VERSION),jenis_sumber='dp')
    return values


class SettlementHTTP(unittest.TestCase):
    def setUp(self):
        self.gate=SimpleNamespace(installed=Mock(return_value=True),ready=Mock(return_value=True),configured=Mock(return_value=True))
        self.conn=MagicMock();self.conn.execute.return_value.fetchone.return_value=(True,)
        self.conn.transaction.return_value.__enter__.return_value=None
        self.write_count=0;self.committed=False;self.fail_commit=False;self.refund_kind='dp'
        self.invoice=dict(id=str(PARENT),nomor='FB-1',revisi=1,tanggal='2026-12-06',pelanggan_id=str(ACTOR),pesanan_id=str(PARENT),sisa_minor=10000,kredit_minor=0,item=[dict(id=str(ITEM),master=dict(nama='Barang A'),sisa_minor=10000)])
        self.order=dict(self.invoice,order=dict(id=str(PARENT),revisi=1,nomor='PJ-1',url='/penjualan/pemesanan/'+str(PARENT)))
        self.fund=dict(id=str(FUND),akar_id=str(ROOT),peristiwa_id=str(VERSION),nomor='DPB-1',pesanan_id=str(PARENT),pelanggan_id=str(ACTOR),tersedia_minor=5000,item=[],legacy=False)
        @contextmanager
        def principal(active,*,read_snapshot=False):
            if not read_snapshot:self.write_count+=1
            yield self.conn
            if not read_snapshot:
                if self.fail_commit:raise OSError('private socket credential text')
                self.committed=True
        self.patches=[patch.object(routes.common,'_gate',return_value=self.gate),patch.object(routes.web,'_session',return_value=ACTIVE),patch.object(routes.common.persediaan_gate,'enabled',return_value=True),patch.object(routes.web,'_principal',side_effect=principal),patch.object(routes.preview_tx,'connection',side_effect=lambda active:principal(active,read_snapshot=True)),patch.object(routes.web,'_csrf'),patch.object(routes.web,'_check_company'),patch.object(routes.read,'invoice',side_effect=lambda *a:deepcopy(self.invoice)),patch.object(routes.read,'order',side_effect=lambda *a:deepcopy(self.order)),patch.object(routes.read,'source',side_effect=self.old),patch.object(routes.read,'fund',side_effect=lambda *a:deepcopy(self.fund)),patch.object(routes.read,'parent',side_effect=lambda c,k,x:deepcopy(self.order if k=='uang_muka'else self.invoice)),patch.object(routes.read,'options',return_value={}),patch.object(routes.read,'is_legacy_dp',return_value=False),patch.object(routes.read,'versions',return_value=[]),patch.object(routes.read,'journals',return_value=[]),patch.object(routes.invoices,'receipt',return_value=None),patch.object(routes.dispatch,'preview_action',return_value=(dict(total_minor=3000,neto_minor=3000,ppn_minor=0,expected_jurnal={}),FP)),patch.object(routes.dispatch,'save_action',return_value=VERSION),patch.object(routes.web,'_stream_page',side_effect=lambda title,active,request,load,scaffold,**kw:HTMLResponse(load())),patch.object(routes,'response_page',side_effect=lambda title,body,active,code=200,**kw:HTMLResponse(body,status_code=code)),patch.object(routes,'checked_json',side_effect=lambda request,active,value,code=200:JSONResponse(value,status_code=code))]
        for item in self.patches:item.start()
        app=FastAPI();app.add_middleware(routes.paging.ListPreferences);app.include_router(routes.router)
        @app.get(routes.BASE+'/{ident}/ubah')
        def invoice_edit(ident:UUID):return {'invoice':str(ident)}
        self.client=TestClient(app);self.client.cookies.set('lajur_csrf','token')
    def tearDown(self):
        for item in reversed(self.patches):item.stop()
    def old(self,conn,kind,root,revision=None):
        values=routes.PARSERS[kind](FormData(payload(kind,'1')));raw=values['raw']
        context=dict(tagihan=str(PARENT))
        if kind=='uang_muka':context=dict(pesanan=str(PARENT),versi_pesanan=1,sumber_dana=str(FUND))
        elif kind=='alokasi':context.update(sumber_dana=str(FUND),versi_dana=str(VERSION))
        elif kind=='refund':context=dict(jenis_sumber=self.refund_kind,tagihan=str(PARENT))
        return dict(id=str(root),peristiwa_id=str(VERSION),jenis=kind,revisi=1,aksi='buat',nomor='TX-1',tanggal='2026-12-06',waktu=None,pengguna_id=str(ACTOR),historical=revision is not None,efektif=True,context=context,isian=raw,snapshot=dict(isian=raw,total_minor=3000,expected_jurnal={}),rincian=dict(total_minor=3000),kredit_tersedia_minor=3000)
    def create_url(self,kind):
        slug=reads.SLUG[kind]
        if kind=='uang_muka':return routes.ORDER+'/'+str(PARENT)+'/dp/'+str(ROOT)+'/simpan'
        if kind=='refund':return routes.BASE+'/dana/'+str(FUND)+'/refund/'+str(ROOT)+'/simpan'
        return routes.BASE+'/'+str(PARENT)+'/'+slug+'/'+str(ROOT)+'/simpan'
    def post(self,url,values):return self.client.post(url,data=values,follow_redirects=False)

    def test_every_create_kind_one_write_and_303_after_commit(self):
        for kind in reads.KINDS:
            with self.subTest(kind=kind):
                self.write_count=0;self.committed=False;routes.dispatch.save_action.reset_mock()
                response=self.post(self.create_url(kind),payload(kind))
                self.assertEqual(response.status_code,303,response.text);self.assertTrue(self.committed);self.assertEqual(self.write_count,1)
                call=routes.dispatch.save_action.call_args.args;self.assertEqual(call[1],kind);self.assertEqual(call[5],'buat')
                self.assertEqual(response.headers['location'],routes.path(kind,ROOT))

    def test_every_preview_kind_readonly(self):
        for kind in reads.KINDS:
            with self.subTest(kind=kind):
                response=self.post(self.create_url(kind)+'/pratinjau',payload(kind))
                self.assertEqual(response.status_code,200,response.text);self.assertEqual(response.json()['fingerprint'],FP)
        self.assertEqual(self.write_count,0);routes.dispatch.save_action.assert_not_called()

    def test_every_existing_kind_changes_through_shared_writer(self):
        for kind in reads.KINDS:
            with self.subTest(kind=kind):
                response=self.post(routes.path(kind,ROOT)+'/simpan',payload(kind,'1'))
                self.assertEqual(response.status_code,303,response.text)
                self.assertEqual(routes.dispatch.save_action.call_args.args[5],'ubah')

    def test_every_delete_is_reversal_action_with_server_original_raw(self):
        for kind in reads.KINDS:
            with self.subTest(kind=kind):
                values={k:v for k,v in payload(kind,'1').items()if k in('csrf','company','permintaan','revisi','fingerprint','aksi')}
                response=self.post(routes.path(kind,ROOT)+'/hapus',values)
                self.assertEqual(response.status_code,303,response.text);self.assertEqual(routes.dispatch.save_action.call_args.args[5],'hapus')
                self.assertEqual(routes.dispatch.save_action.call_args.args[6],self.old(None,kind,ROOT)['isian'])

    def test_delete_confirmation_readonly_and_cancel(self):
        for kind in reads.KINDS:
            with self.subTest(kind=kind):
                response=self.client.get(routes.path(kind,ROOT)+'/hapus')
                self.assertEqual(response.status_code,200,response.text);self.assertIn('Hapus Transaksi',response.text);self.assertIn('Batal',response.text)
                self.assertEqual(routes.dispatch.preview_action.call_args.args[4],'hapus')
        self.assertEqual(self.write_count,0);routes.dispatch.save_action.assert_not_called()

    def test_delete_confirmation_rejected_preview_is_clear_and_never_writes(self):
        routes.dispatch.preview_action.side_effect=routes.Invalid('sumber_dana','DP sudah dialokasikan; buka alokasi sumber terlebih dahulu.')
        for kind in reads.KINDS:
            with self.subTest(kind=kind):
                response=self.client.get(routes.path(kind,ROOT)+'/hapus')
                self.assertEqual(response.status_code,409)
                self.assertIn('DP sudah dialokasikan',response.text)
                self.assertNotIn('Hapus Transaksi',response.text)
                self.assertIn('href="'+routes.path(kind,ROOT)+'"',response.text)
                self.assertIn('Batal dan kembali ke detail',response.text)
        response=self.client.get(routes.ORDER+'/'+str(PARENT)+'/dp/'+str(ROOT)+'/hapus')
        self.assertEqual(response.status_code,409)
        self.assertIn('DP sudah dialokasikan',response.text)
        self.assertEqual(self.write_count,0);self.assertFalse(self.committed)
        routes.dispatch.save_action.assert_not_called()

    def test_delete_confirmation_unavailable_read_is_not_an_unknown_write(self):
        from psycopg import OperationalError
        routes.dispatch.preview_action.side_effect=OperationalError('private socket credential text')
        response=self.client.get(routes.path('uang_muka',ROOT)+'/hapus')
        self.assertEqual(response.status_code,503)
        self.assertIn('Tidak ada perubahan disimpan.',response.text)
        self.assertNotIn('private socket credential text',response.text)
        self.assertNotIn('Hapus Transaksi',response.text)
        self.assertEqual(self.write_count,0);routes.dispatch.save_action.assert_not_called()

    def test_pause_unknown_keeps_key_and_does_not_write(self):
        self.gate.configured.return_value=False
        response=self.post(self.create_url('penerimaan'),payload('penerimaan'))
        self.assertEqual(response.status_code,503);self.assertIn(str(KEY),response.text);routes.dispatch.save_action.assert_not_called()

    def test_pause_known_dp_create_replay_stays_create_when_root_exists(self):
        self.gate.configured.return_value=False;routes.invoices.receipt.return_value=dict(id=str(ROOT),jenis='uang_muka')
        response=self.post(self.create_url('uang_muka'),payload('uang_muka'))
        self.assertEqual(response.status_code,303,response.text);self.assertEqual(routes.dispatch.save_action.call_args.args[5],'buat')

    def test_commit_disconnect_not_success_and_preserves_input_and_key(self):
        self.fail_commit=True
        response=self.post(self.create_url('penerimaan'),payload('penerimaan'))
        self.assertEqual(response.status_code,503);self.assertIn(str(KEY),response.text);self.assertIn('Receipt &lt;safe&gt;',response.text)
        self.assertIn('Periksa hasil',response.text);self.assertNotIn('private socket credential text',response.text)

    def test_delete_uncertain_same_key_retained_and_no_new_confirmation_link(self):
        self.fail_commit=True;kind='penerimaan';values={k:v for k,v in payload(kind,'1').items()if k in('csrf','company','permintaan','revisi','fingerprint','aksi')}
        response=self.post(routes.path(kind,ROOT)+'/hapus',values)
        self.assertEqual(response.status_code,503);self.assertIn(str(KEY),response.text);self.assertIn('fieldset disabled',response.text)
        self.assertNotIn('Buka konfirmasi',response.text)

    def test_old45_receives_exact_form_without_new_parser(self):
        routes.read.is_legacy_dp.return_value=True
        data={'only-legacy':'kept'}
        with patch.object(routes.legacy,'save',side_effect=lambda request,order,root,data:HTMLResponse(data['only-legacy']))as old,patch.dict(routes.PARSERS,uang_muka=Mock(side_effect=AssertionError('new parser called'))):
            response=self.post(self.create_url('uang_muka'),data)
        self.assertEqual(response.text,'kept');old.assert_called_once()

    def test_prepackage_old45_fallback(self):
        self.gate.installed.return_value=False;self.gate.configured.return_value=False
        with patch.object(routes.legacy,'new',return_value=HTMLResponse('old'))as old:
            response=self.client.get(routes.ORDER+'/'+str(PARENT)+'/dp/baru')
        self.assertEqual(response.text,'old');old.assert_called_once()

    def test_invoice_edit_not_captured_by_settlement_slug(self):
        response=self.client.get(routes.BASE+'/'+str(ROOT)+'/ubah')
        self.assertEqual(response.status_code,200);self.assertEqual(response.json()['invoice'],str(ROOT))

    def test_unknown_slug_is_404_and_no_writer(self):
        response=self.post(routes.BASE+'/unknown/'+str(ROOT)+'/simpan',payload('penerimaan'))
        self.assertEqual(response.status_code,404);routes.dispatch.save_action.assert_not_called()

    def test_refund_source_cannot_be_retargeted_by_hidden_fields(self):
        values=payload('refund');values['sumber']=str(ROOT)
        response=self.post(self.create_url('refund'),values)
        self.assertEqual(response.status_code,422);routes.dispatch.save_action.assert_not_called()

    def test_existing_allocation_fund_cannot_be_retargeted(self):
        values=payload('alokasi','1');values['sumber_dana']=str(ROOT)
        response=self.post(routes.path('alokasi',ROOT)+'/simpan',values)
        self.assertEqual(response.status_code,422);routes.dispatch.save_action.assert_not_called()

    def test_dp_order_cannot_be_retargeted(self):
        values=payload('uang_muka');values['pesanan']=str(ROOT)
        response=self.post(self.create_url('uang_muka'),values)
        self.assertEqual(response.status_code,422);routes.dispatch.save_action.assert_not_called()

    def test_csrf_and_company_auth_called_before_writer(self):
        routes.web._csrf.side_effect=HTTPException(403,'Tidak sah.')
        response=self.post(self.create_url('penerimaan'),payload('penerimaan'))
        self.assertEqual(response.status_code,403);routes.dispatch.save_action.assert_not_called()

    def test_historical_detail_readonly_and_canonical_journal_pages(self):
        response=self.client.get(routes.path('penerimaan',ROOT)+'?versi=1&versions_page=2&journals_page=3&per_page=10')
        self.assertEqual(response.status_code,200,response.text);self.assertIn('Versi historis',response.text)
        self.assertNotIn('href="'+routes.path('penerimaan',ROOT)+'/ubah"',response.text)
        self.assertEqual(routes.read.versions.call_args.args[-1],2);self.assertEqual(routes.read.journals.call_args.args[-1],3)
        routes.dispatch.preview_action.assert_not_called()

    def test_status_does_not_publish_other_kind_result(self):
        routes.invoices.receipt.return_value=dict(id=str(ROOT),jenis='retur')
        response=self.client.get(routes.BASE+'/penerimaan/status/'+str(KEY))
        self.assertEqual(response.status_code,200);self.assertNotIn('Buka hasil',response.text)

    def test_invoice_source_get_calls_verified_builder_and_never_writer(self):
        from test_penjualan_kontrak47 import linked
        values=dict(csrf='token',company=str(COMPANY),permintaan=str(KEY),revisi='0',fingerprint='',aksi='simpan',mode_aksi='buat',alasan_koreksi='',ident=str(ROOT),raw=linked())
        app=FastAPI();app.include_router(routes.common.router);client=TestClient(app)
        with patch.object(routes.common.read,'values_from_shipments',return_value=values)as builder,patch.object(routes.common.read,'options',return_value={}):
            response=client.get(routes.BASE+'/baru?sumber='+str(FUND))
        self.assertEqual(response.status_code,200,response.text);self.assertEqual(builder.call_args.args[1],[FUND]);self.assertEqual(self.write_count,0)
        routes.dispatch.save_action.assert_not_called()

    def test_invoice_source_rejects_duplicate_or_unknown_query_before_builder(self):
        app=FastAPI();app.include_router(routes.common.router);client=TestClient(app)
        with patch.object(routes.common.read,'values_from_shipments')as builder:
            for query in('?sumber='+str(FUND)+'&sumber='+str(FUND),'?pengiriman=invalid','?sumber='+str(FUND)+'&raw_total=1'):
                self.assertEqual(client.get(routes.BASE+'/baru'+query).status_code,422)
        builder.assert_not_called()

    def test_invoice_route_ident_is_server_annotated(self):
        from test_penjualan_kontrak47 import invoice
        values=dict(csrf='token',company=str(COMPANY),permintaan=str(KEY),revisi='0',fingerprint=FP,aksi='simpan',mode_aksi='buat',alasan_koreksi='',raw=invoice(),ident='untrusted')
        app=FastAPI();app.include_router(routes.common.router);client=TestClient(app)
        with patch.object(routes.common.form,'parse',return_value=values),patch.object(routes.dispatch,'save_invoice',return_value=ROOT)as writer:
            response=client.post(routes.BASE+'/simpan/'+str(ROOT),data={'x':'x'},follow_redirects=False)
        self.assertEqual(response.status_code,303,response.text);self.assertEqual(writer.call_args.args[2]['ident'],str(ROOT))

    def test_unverified_gate_no_parser_or_writer(self):
        self.gate.ready.return_value=False
        response=self.post(self.create_url('penerimaan'),payload('penerimaan'))
        self.assertEqual(response.status_code,503);routes.dispatch.save_action.assert_not_called()


class ReadAliases(unittest.TestCase):
    def test_display_minor_aliases_are_json_serializable_and_not_business_input(self):
        snapshot=dict(total_minor=2000,sumber=dict(tersedia_minor=10000))
        result=reads.impact('alokasi',snapshot,old=dict(rincian=dict(total_minor=3000)),record=dict(sisa_minor=5000),fund_before=dict(tersedia_minor=7000))
        self.assertEqual(result['sesudah'],dict(tersedia_minor=8000,sisa_minor=6000));json.dumps(result)
        self.assertNotIn('sesudah',snapshot)

    def test_sql_reader_rejects_untrusted_operation_name(self):
        conn=Mock()
        with self.assertRaises(routes.Invalid):reads.source(conn,'evil_sql()',ROOT)
        conn.execute.assert_not_called()

    def test_refund_alias_reconciles_actual_liability_not_customer_net(self):
        result=reads.impact('refund',dict(total_minor=2000),old=dict(rincian=dict(total_minor=1000)),fund_before=dict(tersedia_minor=3000))
        self.assertEqual(result['sebelum']['tersedia_minor'],3000);self.assertEqual(result['sesudah']['tersedia_minor'],2000)

if __name__=='__main__':unittest.main()
