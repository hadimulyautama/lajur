"""Narrow regression for callers of the canonical posting routine changed in0014."""
from datetime import date
from uuid import uuid4
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited,fid
from kontak_pg import base,real
from koreksi_dokumen_pg import lines
from app.faktur_jasa import laporan

with settings(),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
    tenant,actor=a.execute('SELECT perusahaan_id,pengguna_id FROM lajur.konteks()').fetchone()
    doc,key=uuid4(),uuid4();day=date(2026,5,12)
    a.execute("INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(%s,%s,%s,'Jurnal umum regresi0014',%s)",(doc,tenant,actor,Jsonb([dict(akun='5600',debit=100,kredit=0),dict(akun='1110',debit=0,kredit=100)])))
    journal=a.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(doc,day,key)).fetchone()[0]
    assert a.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(doc,day,key)).fetchone()==(journal,)
    assert lines(a,journal)==[('5600',100,0),('1110',0,100)]
    assert b.execute('SELECT id FROM lajur.jurnal WHERE id=%s',(journal,)).fetchone() is None
    service,revision=a.execute("SELECT id,revisi FROM lajur.produk WHERE sku='JASA-FJ-001'").fetchone()
    tax,version=uuid4(),uuid4()
    a.execute("""SELECT lajur.tambah_versi_pajak(%s,0,%s,'PPN jual regresi0014','jual',%s,'2026-05-01',NULL,'terutang',12,'nilai_lain',11,12,'2291','https://jdih.kemenkeu.go.id/dok/pmk-131-tahun-2024','Fixture sintetis',false)""",(tax,'REG-'+tax.hex[:8].upper(),version))
    invoice,postkey,receiptkey=uuid4(),uuid4(),uuid4()
    rows=[dict(produk=str(service),rev=str(revision),qty='1',harga='1110000',mode_ppn='termasuk',versi_ppn=str(version))]
    a.execute("SELECT lajur.simpan_faktur_jasa(%s,0,%s,%s,%s,'2026-05-28','Regresi0014',%s)",(invoice,uuid4(),fid('pelanggan-a'),day,Jsonb(rows)))
    gl=a.execute('SELECT lajur.posting_faktur_jasa(%s,1,%s)',(invoice,postkey)).fetchone()[0]
    assert a.execute('SELECT lajur.posting_faktur_jasa(%s,1,%s)',(invoice,postkey)).fetchone()==(gl,)
    assert lines(a,gl)==[('1200',111000000,0),('2291',0,11000000),('4100',0,100000000)]
    payment=a.execute("SELECT lajur.terima_faktur_jasa(%s,%s,'2026-06-04','1130',40000000)",(invoice,receiptkey)).fetchone()[0]
    assert a.execute("SELECT lajur.terima_faktur_jasa(%s,%s,'2026-06-04','1130',40000000)",(invoice,receiptkey)).fetchone()==(payment,)
    assert lines(a,payment)==[('1130',40000000,0),('1200',0,40000000)]
    report=next(x for x in laporan(a,date(2026,6,4))[0] if x[0]==invoice)
    assert report[7:10]==(111000000,40000000,71000000)
    assert all(x[3]==0 for x in laporan(a,date(2026,6,4))[2])
    print('PASS canonical manual journal, receipt replay, Faktur Jasa PPN snapshot/post/replay/partial receipt, AR710k and tenant control after0014',flush=True)
