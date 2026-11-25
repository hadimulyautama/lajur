"""PPN penjualan jasa: synthetic PostgreSQL only; does not issue tax invoices."""
from datetime import date, timedelta
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from app.faktur_jasa import DETAIL, laporan
from biaya_terutang_pg import fid,limited,settings
from kontak_pg import base, ledger_snapshot,real

DATE=date(2026,5,12)
DUE=date(2026,5,28)
RECEIPT=date(2026,6,4)
CAT,VERSION,SUCCESSOR=uuid4(),uuid4(),uuid4()
CUSTOMER=fid('pelanggan-a')
TAX_SQL="""SELECT lajur.tambah_versi_pajak(%s,%s,'SYN-PPN-JASA','PPN jual sintetis','jual',
   %s,%s,NULL,'terutang',12,'nilai_lain',11,12,'2291',
   'https://jdih.kemenkeu.go.id/dok/pmk-131-tahun-2024','Konfigurasi sintetis 12 × 11/12',%s)"""


def denied(fn,*args):
    try:
        fn(*args)
    except psycopg.errors.InvalidParameterValue:
        pass
    else:
        raise AssertionError('Validasi harus menolak tanpa posting')


with settings(),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
    assert admin.execute("SELECT current_database(),current_setting('server_version_num')").fetchone()==('postgres','180007')
    service,rev=a.execute("SELECT id,revisi FROM lajur.produk WHERE sku='JASA-FJ-001'").fetchone()
    a.execute(TAX_SQL,(CAT,0,VERSION,date(2026,5,1),False))
    def save(doc,mode,harga,version=VERSION,day=DATE):
        rows=[dict(produk=str(service),rev=str(rev),qty='1',harga=harga,mode_ppn=mode,versi_ppn=str(version))]
        return a.execute('SELECT lajur.simpan_faktur_jasa(%s,0,%s,%s,%s,%s,%s,%s)',
                           (doc,uuid4(),CUSTOMER,day,max(day,DUE),'Uji PPN',Jsonb(rows))).fetchone()[0]
    def post(doc,key=None):
        return a.execute('SELECT lajur.posting_faktur_jasa(%s,1,%s)',(doc,key or uuid4())).fetchone()[0]
    def lines(j):
        return a.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(j,)).fetchall()
    base_count=ledger_snapshot(admin)
    bad=uuid4()
    save(bad,'termasuk','1110000',uuid4())
    denied(post,bad)
    assert ledger_snapshot(admin)==base_count

    results=[]
    for mode,amount in [('termasuk','1110000'),('belum_termasuk','1000000')]:
        doc,key=uuid4(),uuid4()
        assert save(doc,mode,amount)==doc
        j=post(doc,key)
        assert post(doc,key)==j
        assert lines(j)==[('1200',111000000,0),('2291',0,11000000),('4100',0,100000000)]
        f=a.execute(DETAIL,(doc,)).fetchone()
        item=f[8][0]
        assert f[11:]==(111000000,111000000)
        assert (item['neto'],item['ppn'],item['nilai'])==(100000000,11000000,111000000)
        assert (item['data_ppn']['nominal'],item['data_ppn']['pembilang'],item['data_ppn']['penyebut'])==(12,11,12)
        assert item['data_ppn']['versi_id']==str(VERSION)
        assert b.execute(DETAIL,(doc,)).fetchone() is None
        results.append((doc,item))

    doc,snapshot=results[0]
    payment=a.execute("SELECT lajur.terima_faktur_jasa(%s,%s,%s,'1130',40000000)",
                      (doc,uuid4(),RECEIPT)).fetchone()[0]
    assert lines(payment)==[('1130',40000000,0),('1200',0,40000000)]
    report=next(row for row in laporan(a,RECEIPT)[0] if row[0]==doc)
    assert report[7:10]==(111000000,40000000,71000000)
    assert all(row[3]==0 for row in laporan(a,RECEIPT)[2])
    assert ledger_snapshot(admin)==[n+d for n,d in zip(base_count,(3,3,8,3),strict=True)]
    successor_date=date.today()+timedelta(days=30)
    a.execute(TAX_SQL,(CAT,1,SUCCESSOR,successor_date,True))
    stale=uuid4()
    save(stale,'belum_termasuk','1000000',VERSION,successor_date)
    denied(post,stale)
    assert a.execute(DETAIL,(doc,)).fetchone()[8][0]==snapshot
    assert not a.execute("SELECT has_function_privilege(current_user,'lajur.hitung_ppn_faktur_jasa(uuid,date,numeric,text,text)','EXECUTE')").fetchone()[0]
    print('PASS purchase-independent sales tax, gross/net, exact configured factor, replay, frozen snapshot, gross receivable and stale-configuration denial')
