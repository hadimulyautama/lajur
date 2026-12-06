"""HTTP adapter regression tests; synthetic stubs, no database/startup/deploy."""
import copy
from contextlib import contextmanager
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock, MagicMock
from uuid import UUID
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from fastapi.responses import HTMLResponse
from starlette.datastructures import FormData
from app import tagihan47_web as routes
from test_penjualan_kontrak47 import invoice

ROOT=UUID('10000000-0000-0000-0000-000000000081')
ACTOR=UUID('10000000-0000-0000-0000-000000000082')
COMPANY=UUID('10000000-0000-0000-0000-000000000083')
KEY=UUID('10000000-0000-0000-0000-000000000084')
ACTIVE=(ACTOR,COMPANY,'hash')
FP='a'*64


class RouterTests(unittest.TestCase):
    def setUp(self):
        self.gate=SimpleNamespace(installed=Mock(return_value=True),ready=Mock(return_value=True),configured=Mock(return_value=True))
        self.conn=MagicMock();self.committed=False;self.fail_commit=False;self.open_modes=[]
        self.values=dict(csrf='token',company=str(COMPANY),permintaan=str(KEY),revisi='0',fingerprint=FP,aksi='simpan',mode_aksi='buat',alasan_koreksi='',raw=invoice())
        self.record=dict(id=str(ROOT),revisi=0,legacy=True,tanggal='2026-12-06',sasaran_id=str(ROOT),editor_isian=invoice(),snapshot=dict(isian=invoice()),item=[],aksi='buat')
        self.conn.execute.return_value.fetchone.return_value=(True,)
        self.conn.transaction.return_value.__enter__.return_value=None
        @contextmanager
        def principal(active,*,read_snapshot=False):
            self.open_modes.append(read_snapshot)
            yield self.conn
            if not read_snapshot:
                if self.fail_commit: raise OSError('private transport detail')
                self.committed=True
        self.patches=[patch.object(routes,'_gate',return_value=self.gate),patch.object(routes.web,'_session',return_value=ACTIVE),patch.object(routes.persediaan_gate,'enabled',return_value=True),patch.object(routes.web,'_principal',side_effect=principal),patch.object(routes.preview_tx,'connection',side_effect=lambda active:principal(active,read_snapshot=True)),patch.object(routes.web,'_csrf'),patch.object(routes.web,'_check_company'),patch.object(routes.read,'options',return_value={}),patch.object(routes.read,'receipt',return_value=None),patch.object(routes.form,'parse',side_effect=lambda data:copy.deepcopy(self.values)),patch.object(routes.web,'_stream_page',side_effect=lambda title,active,request,load,scaffold,**kw:HTMLResponse(load())),patch.object(routes,'response_page',side_effect=lambda title,body,active,code=200,**kw:HTMLResponse(body,status_code=code)),patch.object(routes,'checked_json',side_effect=lambda request,active,value,code=200:__import__('starlette.responses',fromlist=['JSONResponse']).JSONResponse(value,status_code=code))]
        for item in self.patches:item.start()
        app=FastAPI();app.add_middleware(routes.paging.ListPreferences);app.include_router(routes.router);self.client=TestClient(app,raise_server_exceptions=True)
        self.client.cookies.set('lajur_csrf','token')
    def tearDown(self):
        for item in reversed(self.patches):item.stop()
    def post(self,path):return self.client.post(path,data={'legacy-column':'unchanged'},follow_redirects=False)

    def test_save_redirect_only_after_context_commit(self):
        with patch.object(routes.dispatch,'save_invoice',return_value=ROOT)as writer:
            response=self.post(routes.BASE+'/simpan/'+str(ROOT))
        self.assertEqual(response.status_code,303);self.assertTrue(self.committed)
        self.assertEqual(response.headers['location'],routes.BASE+'/'+str(ROOT));writer.assert_called_once()
        self.assertEqual(self.open_modes.count(False),1)

    def test_commit_uncertain_retains_request_and_input_without_success(self):
        self.fail_commit=True
        with patch.object(routes.dispatch,'save_invoice',return_value=ROOT):response=self.post(routes.BASE+'/simpan/'+str(ROOT))
        self.assertEqual(response.status_code,503);self.assertIn(str(KEY),response.text)
        self.assertIn('Periksa hasil',response.text);self.assertNotIn('private transport detail',response.text)
        self.assertIn('Kemasan 25 kg',response.text)

    def test_pause_unknown_no_writer_and_same_key(self):
        self.gate.configured.return_value=False
        with patch.object(routes.dispatch,'save_invoice')as writer:response=self.post(routes.BASE+'/simpan/'+str(ROOT))
        self.assertEqual(response.status_code,503);writer.assert_not_called();self.assertIn(str(KEY),response.text)

    def test_pause_known_still_validates_replay_through_writer(self):
        self.gate.configured.return_value=False;routes.read.receipt.return_value=dict(id=ROOT)
        with patch.object(routes.dispatch,'save_invoice',return_value=ROOT)as writer:response=self.post(routes.BASE+'/simpan/'+str(ROOT))
        self.assertEqual(response.status_code,303);writer.assert_called_once()

    def test_unverified_gate_rejects_before_parse_or_write(self):
        self.gate.ready.return_value=False
        with patch.object(routes.dispatch,'save_invoice')as writer:response=self.post(routes.BASE+'/simpan/'+str(ROOT))
        self.assertEqual(response.status_code,503);routes.form.parse.assert_not_called();writer.assert_not_called()

    def test_legacy_form_is_forwarded_unparsed(self):
        self.gate.installed.return_value=False;self.gate.configured.return_value=False
        def old(request,ident,data):
            self.assertIsInstance(data,FormData);self.assertEqual(data['legacy-column'],'unchanged');return HTMLResponse('legacy')
        with patch.object(routes.legacy,'save',side_effect=old)as old_writer:response=self.post(routes.BASE+'/simpan/'+str(ROOT))
        self.assertEqual(response.text,'legacy');old_writer.assert_called_once();routes.form.parse.assert_not_called()

    def test_new_only_routes_absent_before_package(self):
        self.gate.installed.return_value=False;self.gate.configured.return_value=False
        for suffix in ('ubah','duplikat','hapus'):
            self.assertEqual(self.client.get(routes.BASE+'/'+str(ROOT)+'/'+suffix).status_code,404)

    def test_preview_readonly_and_no_writer(self):
        with patch.object(routes.dispatch,'preview_invoice',return_value=({'total_minor':100},FP))as preview,patch.object(routes.dispatch,'save_invoice')as writer:
            response=self.post(routes.BASE+'/simpan/'+str(ROOT)+'/pratinjau')
        self.assertEqual(response.status_code,200);preview.assert_called_once();writer.assert_not_called()
        self.assertNotIn(False,self.open_modes);self.assertFalse(self.committed)

    def test_csrf_rejection_cannot_call_writer(self):
        routes.web._csrf.side_effect=HTTPException(403,'Permintaan tidak sah.')
        with patch.object(routes.dispatch,'save_invoice')as writer:response=self.post(routes.BASE+'/simpan/'+str(ROOT))
        self.assertEqual(response.status_code,403);writer.assert_not_called()

    def test_duplicate_get_fresh_identity_and_no_stock_cash_source(self):
        self.record['editor_isian']['alokasi_dp']=[dict(sumber=str(ROOT),versi=str(ROOT),item=self.record['editor_isian']['item'][0]['id'],jumlah='5')]
        with patch.object(routes.read,'source',return_value=self.record),patch.object(routes.dispatch,'save_invoice')as writer:
            response=self.client.get(routes.BASE+'/'+str(ROOT)+'/duplikat')
        self.assertEqual(response.status_code,200);writer.assert_not_called();self.assertNotIn(False,self.open_modes)
        self.assertIn('name="mode_aksi" value="buat"',response.text)
        self.assertNotIn('name="dp.0.sumber"',response.text.split('<template')[0]);self.assertNotIn(str(KEY),response.text)
        self.assertNotIn('action="'+routes.BASE+'/simpan/'+str(ROOT)+'"',response.text)

    def test_legacy_revision_zero_editor_uses_correction_mode(self):
        with patch.object(routes.read,'source',return_value=self.record),patch.object(routes,'_actions',side_effect=lambda c,r:dict(r,can_edit=True)):
            response=self.client.get(routes.BASE+'/'+str(ROOT)+'/ubah')
        self.assertEqual(response.status_code,200);self.assertIn('name="mode_aksi" value="ubah"',response.text)
        self.assertIn('name="revisi" value="0"',response.text)

    def test_delete_save_redirect_only_after_commit(self):
        values=dict(csrf='token',company=str(COMPANY),permintaan=str(KEY),revisi='0',fingerprint=FP,aksi='simpan',alasan='Transaksi ini salah catat.')
        with patch.object(routes.dispatch,'delete_invoice',return_value=ROOT)as writer:
            response=self.client.post(routes.BASE+'/'+str(ROOT)+'/hapus',data=values,follow_redirects=False)
        self.assertEqual(response.status_code,303);self.assertTrue(self.committed);writer.assert_called_once()
        self.assertEqual(self.open_modes.count(False),1)

    def test_list_uses_request_size_and_does_not_render_next_page_row(self):
        records=[dict(id=str(ROOT),nomor='FB-'+str(i),tanggal='2026-12-06')for i in range(21)]
        def listing(conn,page,query,status):
            self.assertEqual(routes.paging.size(),20);self.assertEqual((page,query,status),(2,'term','sebagian'));return records
        with patch.object(routes.read,'listing',side_effect=listing):
            response=self.client.get(routes.BASE+'?page=2&per_page=20&q=term&status=sebagian')
        self.assertEqual(response.status_code,200);self.assertIn('FB-19',response.text);self.assertNotIn('FB-20',response.text)
        self.assertIn('data-list-size="20"',response.text)

    def test_historical_version_has_no_mutating_actions_and_independent_pages(self):
        record=dict(self.record,historical=True)
        with patch.object(routes.read,'source',return_value=record)as source,patch.object(routes.read,'history',return_value=[])as history,patch.object(routes.read,'versions',return_value=[])as versions,patch.object(routes.read,'journals',return_value=[])as journals,patch.object(routes.dispatch,'preview_delete_invoice')as deletion:
            response=self.client.get(routes.BASE+'/'+str(ROOT)+'?versi=0&history_page=2&versions_page=3&journals_page=4&per_page=10')
        self.assertEqual(response.status_code,200);self.assertIn('Versi historis',response.text)
        self.assertNotIn('href="'+routes.BASE+'/'+str(ROOT)+'/ubah"',response.text);deletion.assert_not_called()
        self.assertEqual(source.call_args.kwargs['revision'],0)
        self.assertEqual(history.call_args.args[-1],2);self.assertEqual(versions.call_args.args[-1],3);self.assertEqual(journals.call_args.args[-1],4)
        self.assertIn('seluruh waktu',response.text)

    def test_delete_duplicate_controls_rejected(self):
        data=FormData([('csrf','x'),('company',str(COMPANY)),('permintaan',str(KEY)),('revisi','0'),('fingerprint',FP),('aksi','simpan'),('alasan','x'),('alasan','y')])
        with self.assertRaises(routes.Invalid):routes._delete_values(data)

if __name__=='__main__':unittest.main()
