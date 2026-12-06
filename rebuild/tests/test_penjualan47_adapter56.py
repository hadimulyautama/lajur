"""Transport integration: real adapters -> strict contract, no privilege edits."""
import sys
from datetime import date
from pathlib import Path
from unittest import TestCase
from uuid import UUID
import psycopg
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from starlette.datastructures import FormData
from app import tagihan47 as dispatch, tagihan47_read as reads
from app import tagihan47_aksi_read as actions, tagihan47_aksi_web as routes
from test_penjualan_kontrak47 import invoice
from test_tagihan47_aksi_web import payload

ROOT=UUID(int=91);KEY=UUID(int=92);PARENT=UUID(int=93);VERSION=UUID(int=94);FP='a'*64


class Connection:
    penjualan_preview=False
    def __init__(self,result=None,error=None):
        self.result=result;self.error=error;self.calls=[]
    def execute(self,sql,args):
        self.calls.append((sql,args))
        if self.error:raise self.error
        return self
    def fetchone(self):return (self.result,)


class Adapter56(TestCase):
    def test_invoice_preview_and_save_use_one_strict_entry_and_plain_raw(self):
        values=dict(raw=invoice(),revisi='0',permintaan=str(KEY),fingerprint=FP)
        conn=Connection(dict(kind='preview',data=dict(snapshot={'total_minor':100},fingerprint=FP)))
        self.assertEqual(dispatch.preview_invoice(conn,ROOT,values),({'total_minor':100},FP))
        sql,args=conn.calls[0]
        self.assertEqual(sql,'SELECT lajur.permintaan_penjualan56(%s,%s)')
        self.assertEqual(args[0],'pratinjau_tagihan47')
        self.assertIs(type(args[1].obj['raw']),dict)
        self.assertNotIn('actor',args[1].obj);self.assertNotIn('perusahaan',args[1].obj)
        conn=Connection(dict(kind='event',data=str(ROOT)))
        self.assertEqual(dispatch.save_invoice(conn,ROOT,values),ROOT)
        self.assertEqual(conn.calls[0][1][1].obj['key'],str(KEY))

    def test_all_five_action_writes_keep_route_context_and_request_key(self):
        context=dict(tagihan=PARENT,pesanan=PARENT,versi_pesanan=1,
                     sumber_dana=ROOT,versi_dana=VERSION,jenis_sumber='dp')
        expected={'penerimaan':'simpan_penerimaan47','uang_muka':'simpan_dp_penjualan47',
                  'alokasi':'simpan_alokasi_dp47','retur':'simpan_retur47','refund':'simpan_refund47'}
        for kind,operation in expected.items():
            with self.subTest(kind=kind):
                raw=routes.PARSERS[kind](FormData(payload(kind)))['raw']
                conn=Connection(dict(kind='event',data=str(VERSION)))
                self.assertEqual(dispatch.save_action(conn,kind,ROOT,0,KEY,'buat',raw,FP,context),VERSION)
                sql,args=conn.calls[0];body=args[1].obj
                self.assertEqual(args[0],operation);self.assertEqual(body['key'],str(KEY))
                self.assertEqual(body['fp'],FP);self.assertEqual(body['akar'],str(ROOT))
                self.assertIs(type(body['raw']),dict)
                self.assertEqual(len(conn.calls),1)

    def test_permission_denial_propagates_without_retry_or_direct_fallback(self):
        for run in (
            lambda conn:dispatch.preview_invoice(conn,ROOT,dict(raw=invoice(),revisi='0')),
            lambda conn:reads.source(conn,ROOT),
            lambda conn:actions.fund(conn,ROOT)):
            with self.subTest(run=run):
                conn=Connection(error=psycopg.errors.InsufficientPrivilege('denied'))
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):run(conn)
                self.assertEqual(len(conn.calls),1)
                self.assertEqual(conn.calls[0][0],'SELECT lajur.permintaan_penjualan56(%s,%s)')

    def test_readers_unwrap_envelope_without_legacy_fallback(self):
        conn=Connection(dict(kind='object',data=dict(id=str(ROOT),snapshot={})))
        self.assertEqual(reads.source(conn,ROOT,cutoff=date(2026,12,6))['id'],str(ROOT))
        self.assertEqual(conn.calls[0][1][1].obj['cutoff'],'2026-12-06')
        conn=Connection(dict(kind='rows',data=[dict(id=str(ROOT),snapshot={})]))
        self.assertEqual(len(reads.listing(conn)),1)
        conn=Connection(dict(kind='rows',data=[]))
        self.assertEqual(actions.return_sources(conn,ROOT),[])
        self.assertEqual(actions.funds(conn,ROOT)['items'],[])

    def test_wrong_envelope_cannot_be_reported_as_posted_event(self):
        conn=Connection(dict(kind='preview',data=dict(snapshot={},fingerprint=FP)))
        with self.assertRaises(ValueError):
            dispatch.delete_invoice(conn,ROOT,1,KEY,'Salah catat',FP)
        self.assertEqual(len(conn.calls),1)
