"""Deletion entry, signed confirmation and terminal recovery without financial writes."""
from contextlib import nullcontext
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode
from uuid import uuid4
from unittest.mock import Mock,patch
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import psycopg
from fastapi import FastAPI,HTTPException
from fastapi.testclient import TestClient
from fastapi.responses import JSONResponse
from app import faktur_hapus_web as remove,faktur_jasa_web as base


class DeleteContract(unittest.TestCase):
    def test_static_deleted_history_precedes_uuid_detail_and_post_routes_are_distinct(self):
        app=FastAPI();app.include_router(remove.router);app.include_router(base.router)
        static=next(r for r in app.routes if r.path=='/penjualan/riwayat-dihapus')
        generic=next(r for r in app.routes if r.path=='/penjualan/{ident}' and 'GET' in r.methods)
        self.assertLess(app.routes.index(static),app.routes.index(generic))
        fields={k:'x' for k in remove.FIELDS};fields['aksi']='hapus';ident=uuid4()
        with patch.object(remove,'process',return_value=JSONResponse({'handler':'hapus'})):
            response=TestClient(app).post('/penjualan/'+str(ident)+'/hapus',content=urlencode(fields),headers={'content-type':'application/x-www-form-urlencoded'})
        self.assertEqual(response.status_code,200);self.assertEqual(response.json()['handler'],'hapus')

    def test_confirmation_token_binds_actor_company_session_source_key_revision_and_snapshot(self):
        args=[(uuid4(),uuid4(),b'session-a'),uuid4(),uuid4(),2,'a'*64]
        with patch.object(remove.web,'_settings',return_value=('host',b'synthetic-delete-secret')):
            token=remove.signature(*args)
            variants=[]
            for i,v in [(0,(uuid4(),args[0][1],args[0][2])),(0,(args[0][0],uuid4(),args[0][2])),(0,(args[0][0],args[0][1],b'session-b')),(1,uuid4()),(2,uuid4()),(3,3),(4,'b'*64)]:
                other=list(args);other[i]=v;variants.append(other)
            self.assertTrue(all(remove.signature(*x)!=token for x in variants))

    def test_forged_confirmation_stops_before_writing(self):
        active=(uuid4(),uuid4(),b'session');ident,key=uuid4(),uuid4();conn=Mock()
        fields=dict(csrf='x',company=str(active[1]),key=str(key),rev='1',aksi='hapus',fingerprint='a'*64,tinjauan='b'*64,catatan='')
        with patch.object(remove.base,'_auth',return_value=(active,1,key)),patch.object(remove.gate,'enabled',return_value=True),patch.object(remove,'signature',return_value='c'*64),patch.object(remove.web,'_principal',return_value=nullcontext(conn)):
            with self.assertRaises(HTTPException) as error:remove.process(SimpleNamespace(),ident,fields)
        self.assertEqual(error.exception.status_code,409);conn.execute.assert_not_called()

    def test_context_revoked_between_access_check_and_writer_is_403_without_retry_or_detail_leak(self):
        active=(uuid4(),uuid4(),b'session');ident,key=uuid4(),uuid4();conn=Mock()
        fields=dict(csrf='x',company=str(active[1]),key=str(key),rev='1',aksi='hapus',fingerprint='a'*64,tinjauan='b'*64,catatan='Catatan operator')
        conn.execute.side_effect=psycopg.errors.NoDataFound('Synthetic revoked context')
        with patch.object(remove.base,'_auth',return_value=(active,1,key)),patch.object(remove.gate,'enabled',return_value=True), \
             patch.object(remove.gate,'ready',return_value=True),patch.object(remove,'signature',return_value='b'*64), \
             patch.object(remove,'fresh'),patch.object(remove.web,'_principal',return_value=nullcontext(conn)),patch.object(remove,'plan') as recovery:
            with self.assertRaises(HTTPException) as error:remove.process(SimpleNamespace(),ident,fields)
        self.assertEqual(error.exception.status_code,403);self.assertIn('Hak akses berubah',error.exception.detail)
        self.assertEqual(conn.execute.call_count,1);recovery.assert_not_called()

    def test_blocked_confirmation_has_reason_and_retained_escaped_note_without_delete_form(self):
        ident=uuid4();row=(ident,'FJ-SYN',uuid4(),'Pelanggan',date(2026,7,1),date(2026,7,31),'',[],[],1,uuid4(),111000000,111000000)
        data=dict(row=row,meta=dict(number='FJ-SYN',version=1,successor=None),removed=None,reason='Periode terkunci',fp='')
        html=remove.confirmation(SimpleNamespace(),(uuid4(),uuid4(),b'session'),ident,uuid4(),data,note='<img src=x>',error='Periksa kembali')
        self.assertIn('Periode terkunci',html);self.assertIn('&lt;img',html);self.assertNotIn('<img',html);self.assertNotIn('id="invoice-delete-form"',html)

    def test_confirm_shows_snapshot_vat_without_calling_tax_calculator_and_one_delete_action(self):
        ident=uuid4();row=(ident,'FJ-SYN',uuid4(),'Pelanggan',date(2026,7,1),date(2026,7,31),'',[],[dict(ppn=11000000)],1,uuid4(),111000000,111000000)
        data=dict(row=row,meta=dict(number='FJ-SYN',version=1),removed=None,reason='',fp='a'*64)
        with patch.object(remove.web,'_settings',return_value=('host',b'synthetic-delete-secret')),patch.object(remove.web,'_hidden',return_value=''),patch.object(remove.web,'_company_hidden',return_value=''):
            html=remove.confirmation(SimpleNamespace(cookies={}), (uuid4(),uuid4(),b'session'),ident,uuid4(),data)
        self.assertIn('PPN Jual',html);self.assertIn('Rp110.000,00',html);self.assertIn('Kas dan bank tidak berubah',html)
        self.assertIn('01-07-2026',html);self.assertEqual(html.count('type="submit"'),1);self.assertIn('<textarea',html)


if __name__=='__main__':unittest.main()
