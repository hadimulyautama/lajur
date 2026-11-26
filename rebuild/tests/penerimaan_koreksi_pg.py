"""Targeted receipt oracle; guarded synthetic PostgreSQL only, never hosted data."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from uuid import UUID,uuid4
from unittest.mock import patch

import psycopg
from psycopg.types.json import Jsonb
from app import faktur_jasa,penerimaan_koreksi_gate as gate
from biaya_terutang_pg import fid,limited,settings
from kontak_pg import base,login,real,origin
from produk_pg import expect,submit

START=date(2026,7,1);A_DAY=date(2026,7,2);B_DAY=date(2026,7,3)
TABLES=('draf','jurnal','baris_jurnal','audit_posting','audit_draf','terima_faktur_jasa','audit_faktur_jasa','koreksi_penerimaan_jasa','reservasi_koreksi_penerimaan')


def counts(c):
    return tuple(c.execute('SELECT count(*) FROM lajur.'+name).fetchone()[0] for name in TABLES)


def snapshot(c,doc,receipt):
    return c.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM(SELECT lajur.snapshot_koreksi_penerimaan(%s,%s) s) q",(doc,receipt)).fetchone()


def correct(c,doc,receipt,key,fp,bank='1130',amount=30000000,note='Data sintetis'):
    return c.execute('SELECT lajur.koreksi_penerimaan_jasa(%s,%s,%s,%s,%s,%s,%s)',(doc,receipt,key,fp,bank,amount,note)).fetchone()[0]


def receive(c,doc,amount=40000000,day=A_DAY,bank='1130',key=None):
    return c.execute('SELECT lajur.terima_faktur_jasa(%s,%s,%s,%s,%s)',(doc,key or uuid4(),day,bank,amount)).fetchone()[0]


def balance(c,doc):
    return faktur_jasa.execute(c,faktur_jasa.DETAIL,(doc,)).fetchone()[12]


def lines(c,j):
    return c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(j,)).fetchall()


def rejects(c,admin,fn,*args):
    before=counts(admin)
    try:fn(c,*args)
    except psycopg.Error as error:assert error.sqlstate in ('P0001','P0003','22023','42501','23514','23505'),(error.sqlstate,str(error))
    else:raise AssertionError('Operation must reject')
    assert counts(admin)==before


def document(c,service,*,price='500000',items=None):
    doc=uuid4();data=items or [dict(produk=str(service),rev='1',qty='2',harga=price)]
    c.execute('SELECT lajur.simpan_faktur_jasa(%s,0,%s,%s,%s,%s,%s,%s)',(doc,uuid4(),fid('pelanggan-a'),START,date(2026,7,31),'Penerimaan sintetis19',Jsonb(data)))
    j=c.execute('SELECT lajur.posting_faktur_jasa(%s,1,%s)',(doc,uuid4())).fetchone()[0]
    a=receive(c,doc);b=receive(c,doc,10000000,B_DAY,'1120')
    return doc,j,a,b


def run():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15444'
    with settings(),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
        assert admin.execute("SELECT current_setting('server_version_num')").fetchone()==('180007',)
        assert gate.ready(admin) and gate.ready(a)
        client=login('a');company=a.execute('SELECT perusahaan_id FROM lajur.konteks()').fetchone()[0]
        service=uuid4();p=dict(company=str(company),csrf=client.cookies['lajur_csrf'],sku='RC19-'+service.hex[:12],nama='Jasa QA penerimaan19',jenis='jasa',kategori='Jasa',deskripsi='Sintetis',dasar='jam',dijual='1',jual='500000',beli='',akun_jual='4100',akun_beli='',aktif='1',revisi='0')
        expect(submit(client,'/produk/'+str(service),p),303)
        samples={}
        for name,bank,amount,wanted in [('bank','1120',40000000,50000000),('amount','1130',30000000,60000000)]:
            doc,j,pa,pb=document(a,service);original=[lines(a,x) for x in (j,pa,pb)];s,fp=snapshot(a,doc,pa);before=counts(admin);key=uuid4()
            new=correct(a,doc,pa,key,fp,bank,amount)
            assert balance(a,doc)==wanted
            assert [lines(a,x) for x in (j,pa,pb)]==original
            k=a.execute('SELECT pembalik_id,pengganti_id,versi FROM lajur.koreksi_penerimaan_jasa WHERE asal_id=%s',(pa,)).fetchone()
            assert k[1:]==(new,2) and lines(a,k[0])==[(ac,cr,dr) for ac,dr,cr in original[1]]
            assert lines(a,new)==[(bank,amount,0),('1200',0,amount)]
            assert correct(a,doc,pa,key,fp,bank,amount)==new
            assert counts(admin)==tuple(x+y for x,y in zip(before,(2,2,4,2,2,1,0,1,3),strict=True)),(before,counts(admin))
            rejects(a,admin,correct,doc,pa,uuid4(),fp,bank,amount)
            rejects(a,admin,correct,doc,pa,key,fp,bank,amount+1)
            rejects(b,admin,correct,doc,new,uuid4(),fp,bank,amount)
            assert b.execute('SELECT * FROM lajur.koreksi_penerimaan_jasa WHERE faktur_id=%s',(doc,)).fetchall()==[]
            # Every cutoff is compared against the actual AR GL, not only a zero delta.
            for day,expected in [(START,100000000),(A_DAY,100000000-amount),(B_DAY,wanted)]:
                report=faktur_jasa.laporan(a,day)
                row=next(x for x in report[0] if x[0]==doc)
                assert row[9]==expected,(name,day,row)
                assert all(x[1]==x[2] and x[3]==0 for x in report[2]),report[2]
            with patch.dict(os.environ,{'LAJUR_KOREKSI_PENERIMAAN_ENABLED':'0'}):assert balance(a,doc)==wanted
            samples[name]=dict(invoice=str(doc),original=str(pa),replacement=str(new),other=str(pb),invoice_journal=str(j),key=str(key),fingerprint=fp)
        # Capacity after correction uses effective receipts: A300+B100 permits 600.
        amount_case=samples['amount'];doc=UUID(amount_case['invoice']);receive(a,doc,60000000,B_DAY,'1130');assert balance(a,doc)==0
        rejects(a,admin,receive,doc,1,B_DAY,'1130')
        # Repeat correction and replay the older completed request after it becomes stale.
        case=samples['bank'];doc=UUID(case['invoice']);leaf=UUID(case['replacement']);s,fp=snapshot(a,doc,leaf)
        leaf2=correct(a,doc,leaf,uuid4(),fp,'1120',25000000);assert balance(a,doc)==65000000
        assert correct(a,doc,UUID(case['original']),UUID(case['key']),case['fingerprint'],'1120',40000000)==leaf
        # Stale fingerprint includes B/new receipts, even if A itself remains unchanged.
        doc,j,pa,pb=document(a,service);s,fp=snapshot(a,doc,pa);receive(a,doc,1000000,B_DAY,'1120')
        rejects(a,admin,correct,doc,pa,uuid4(),fp)
        # Concurrent same-key replay and competing corrections on the same leaf.
        doc,j,pa,pb=document(a,service);s,fp=snapshot(a,doc,pa);key=uuid4()
        def race(k):
            with limited('a') as c:
                try:return ('ok',str(correct(c,doc,pa,k,fp)))
                except psycopg.Error as e:return ('error',e.sqlstate)
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(race,[key,key]))
        assert results[0]==results[1] and results[0][0]=='ok',results
        doc,j,pa,pb=document(a,service);s,fp=snapshot(a,doc,pa)
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(race,[uuid4(),uuid4()]))
        assert sum(x[0]=='ok' for x in results)==1,results
        # Fresh specimens reserved for independent browser QA; do not mutate them here.
        for name in ('browser-bank-390','browser-amount-1366','browser-cancel','browser-stale','browser-nojs'):
            doc,j,pa,pb=document(a,service);samples[name]=dict(invoice=str(doc),original=str(pa),other=str(pb),invoice_journal=str(j))
        receipt=dict(result='PASS',environment='synthetic-only localhost15444 PostgreSQL18.7/schema19',service=str(service),fixtures=samples,
          checks=['bank-only500000','amount600000','cutoffAndActualAR','immutableInvoice/A/B','mirrorAndReplacement','replayAndConflict','tenantB','flagOffReader','newReceiptCapacity','secondCorrection','staleAllReceipts','concurrentSameKey','concurrentLeaf'])
        target=Path(os.environ['LAJUR_RECEIPT_TEST_BASE'])/'owner-oracle.json';target.write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))


if __name__=='__main__':run()
