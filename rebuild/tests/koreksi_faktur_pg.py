"""Bounded invoice-correction oracle on a guarded synthetic PostgreSQL clone."""
from datetime import date
from pathlib import Path
from uuid import uuid4
import json,os
import psycopg
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited,fid
from kontak_pg import real,base
from app import faktur_jasa,faktur_koreksi_gate as gate

DAY=date(2026,7,1);DUE=date(2026,7,31)
TABLES=('draf','jurnal','baris_jurnal','audit_draf','audit_posting','faktur_jasa','audit_faktur_jasa','terima_faktur_jasa','koreksi_faktur_jasa','reservasi_koreksi_faktur')


def counts(c):return tuple(c.execute('SELECT count(*) FROM lajur.'+t).fetchone()[0] for t in TABLES)
def lines(c,j):return c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(j,)).fetchall()
def snap(c,doc):return c.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM(SELECT lajur.snapshot_koreksi_faktur(%s)s)q",(doc,)).fetchone()
def master(c,customer):return c.execute("""SELECT encode(sha256(convert_to(jsonb_build_object('pelanggan',id,'revisi',revisi,
 'piutang',coalesce(nullif(detail->>'akun_piutang',''),'1200'))::text,'UTF8')),'hex') FROM lajur.kontak WHERE id=%s""",(customer,)).fetchone()[0]
def correct(c,doc,key,fp,customer,items,note='Koreksi sintetis',master_fp=None):
    return c.execute('SELECT lajur.koreksi_faktur_jasa(%s,%s,%s,%s,%s,%s,%s,%s,%s)',
        (doc,key,fp,master_fp or master(c,customer),customer,DUE,'Faktur sintetis20',Jsonb(items),note)).fetchone()[0]
def reject(c,admin,fn,*args,**kwargs):
    before=counts(admin)
    try:fn(c,*args,**kwargs)
    except psycopg.Error as error:assert error.sqlstate in('P0001','P0003','22023','23514','23505','42501'),(error.sqlstate,str(error))
    else:raise AssertionError('Must reject without partial writes')
    assert counts(admin)==before


def run():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER') in('synthetic-only-15449','synthetic-only-15451')
    out=Path(os.environ['LAJUR_INVOICE_TEST_BASE'])
    with settings(),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
        assert admin.execute("SELECT current_setting('server_version_num')").fetchone()==('180007',)
        assert gate.ready(a)
        service,revision=a.execute("SELECT id,revisi FROM lajur.produk WHERE aktif AND dijual AND jenis='jasa' AND coalesce(nullif(akun_jual,''),'4100')='4100' ORDER BY id LIMIT 1").fetchone()
        cat,version=uuid4(),uuid4();customer=fid('pelanggan-a')
        a.execute("""SELECT lajur.tambah_versi_pajak(%s,0,%s,'PPN koreksi sintetis','jual',%s,%s,NULL,
          'terutang',12,'nilai_lain',11,12,'2291','https://jdih.kemenkeu.go.id/dok/pmk-131-tahun-2024','12 x 11/12 sintetis',false)""",
          (cat,'KF20-'+cat.hex[:10].upper(),version,date(2026,5,1)))
        def items(price):return [dict(produk=str(service),rev=str(revision),qty='1',harga=price,mode_ppn='belum_termasuk',versi_ppn=str(version))]
        source=uuid4()
        a.execute('SELECT lajur.simpan_faktur_jasa(%s,0,%s,%s,%s,%s,%s,%s)',(source,uuid4(),customer,DAY,DUE,'Faktur sintetis20',Jsonb(items('1000000'))))
        original=a.execute('SELECT lajur.posting_faktur_jasa(%s,1,%s)',(source,uuid4())).fetchone()[0]
        original_row=a.execute('SELECT to_jsonb(f) FROM lajur.faktur_jasa f WHERE id=%s',(source,)).fetchone()[0]
        original_lines=lines(a,original);assert original_lines==[('1200',111000000,0),('2291',0,11000000),('4100',0,100000000)]
        s,fp=snap(a,source);key=uuid4();first=correct(a,source,key,fp,customer,items('1200000'))
        after=counts(admin);assert correct(a,source,key,fp,customer,items('1200000'))==first and counts(admin)==after
        reject(a,admin,correct,source,key,fp,customer,items('1200001'))
        reject(b,admin,correct,source,uuid4(),fp,customer,items('1200000'),master_fp=master(a,customer))
        row=faktur_jasa.execute(a,faktur_jasa.DETAIL,(first,)).fetchone();assert row[11:]==(133200000,133200000)
        second_original=row[10];second_original_lines=lines(a,second_original)
        s,fp2=snap(a,first);second=correct(a,first,uuid4(),fp2,customer,items('700000'))
        after=counts(admin);assert correct(a,source,key,fp,customer,items('1200000'))==first and counts(admin)==after
        assert a.execute('SELECT to_jsonb(f) FROM lajur.faktur_jasa f WHERE id=%s',(source,)).fetchone()[0]==original_row
        assert lines(a,original)==original_lines and lines(a,second_original)==second_original_lines
        chain=a.execute('SELECT asal_id,pengganti_id,pembalik_id,versi FROM lajur.koreksi_faktur_jasa WHERE akar_id=%s ORDER BY versi',(source,)).fetchall()
        assert [(r[0],r[1],r[3]) for r in chain]==[(source,first,2),(first,second,3)]
        assert lines(a,chain[0][2])==[(ac,cr,dr) for ac,dr,cr in original_lines]
        assert lines(a,chain[1][2])==[(ac,cr,dr) for ac,dr,cr in second_original_lines]
        current=faktur_jasa.execute(a,faktur_jasa.DETAIL,(second,)).fetchone()
        assert current[11:]==(77700000,77700000)
        journals=[original,chain[0][2],second_original,chain[1][2],current[10]]
        aggregate=a.execute('SELECT akun,sum(debit-kredit) FROM lajur.baris_jurnal WHERE jurnal_id=ANY(%s::uuid[]) GROUP BY akun ORDER BY akun',(journals,)).fetchall()
        assert aggregate==[('1200',77700000),('2291',-7700000),('4100',-70000000)],aggregate
        for day,wanted in[(date(2026,6,30),None),(DAY,77700000),(DUE,77700000)]:
            docs,aging,checks=faktur_jasa.laporan(a,day)
            rows=[r for r in docs if r[0] in(source,first,second)]
            assert (len(rows)==0 if wanted is None else len(rows)==1 and rows[0][0]==second and rows[0][9]==wanted),(day,rows)
            assert all(r[1]==r[2] and r[3]==0 for r in checks),checks
        # A stale tab cannot attach a payment to a replaced source.
        reject(a,admin,lambda c:c.execute("SELECT lajur.terima_faktur_jasa(%s,%s,%s,'1130',20000000)",(source,uuid4(),DAY)))
        s,unpaid_fp=snap(a,second)
        receipt=a.execute("SELECT lajur.terima_faktur_jasa(%s,%s,%s,'1130',20000000)",(second,uuid4(),DAY)).fetchone()[0]
        assert faktur_jasa.execute(a,faktur_jasa.DETAIL,(second,)).fetchone()[12]==57700000
        reject(a,admin,correct,second,uuid4(),unpaid_fp,customer,items('800000'))
        # Receipt19 still operates on the physical successor and its own AR snapshot.
        rs,rfp=a.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex') FROM(SELECT lajur.snapshot_koreksi_penerimaan(%s,%s)s)q",(second,receipt)).fetchone()
        replacement_receipt=a.execute("SELECT lajur.koreksi_penerimaan_jasa(%s,%s,%s,%s,'1120',10000000,'Regresi schema19')",(second,receipt,uuid4(),rfp)).fetchone()[0]
        assert faktur_jasa.execute(a,faktur_jasa.DETAIL,(second,)).fetchone()[12]==67700000
        assert all(x[3]==0 for x in faktur_jasa.laporan(a,DUE)[2])
        result=dict(status='PASS',scope='owner synthetic exploration15449/schema20',source=str(source),first=str(first),second=str(second),original=str(original),service=str(service),service_revision=revision,tax_version=str(version),customer=str(customer),receipt=str(replacement_receipt),
          checks=['limited-role-deferred-commit','PPN1110to1332to777','second-mirrors-first','immutable-originals','four-keys','completed-replay-after-second','conflict','tenantB','logical-leaf-only','cutoff','all-original-mirror-new-AR-GL','stale-old-payment','raw-receipt-denial','receipt19-on-successor'])
        (out/'owner-oracle.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))


if __name__=='__main__':run()
