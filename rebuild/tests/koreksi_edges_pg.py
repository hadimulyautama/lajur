"""Synthetic risk-focused accounting, canonical-posting and concurrency checks."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID,uuid4
from psycopg.types.json import Jsonb
import psycopg
from biaya_terutang_pg import limited,settings,fid
from kontak_pg import base,real
from koreksi_dokumen_pg import DAY,CALL,ap,all_rows,lines,rejected
from app import dokumen_biaya_laporan as reports,dokumen_biaya_koreksi as domain


def checks():
    with settings(),real(**base,autocommit=True) as admin,limited('a') as a:
        tenant,actor=a.execute('SELECT perusahaan_id,pengguna_id FROM lajur.konteks()').fetchone()
        def create(rows):
            doc=uuid4();rev=a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'EDIT-EDGE-SYNTHETIC',%s)",(doc,uuid4(),DAY,Jsonb(rows))).fetchone()[0]
            gl=a.execute('SELECT lajur.posting_multibaris_biaya(%s,%s,%s)',(doc,rev,uuid4())).fetchone()[0]
            return doc,rev,gl
        def edit(doc,rows,key=None):return a.execute(CALL,(doc,1,key or uuid4(),'EDIT-EDGE-SYNTHETIC',Jsonb(rows),'Perbaikan edge sintetis')).fetchone()[0]
        tax,version=uuid4(),uuid4()
        a.execute("""SELECT lajur.tambah_versi_pajak(%s,0,%s,'PPN beli koreksi sintetis','beli',%s,
          '2026-07-01',NULL,'terutang',11,'umum',1,1,'1291',
          'https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021','Fixture perhitungan',false)""",(tax,'EDIT-'+tax.hex[:8].upper(),version))
        def taxed(amount,credit='masukan',mode='belum_termasuk'):return ap(amount,mode_pajak=mode,versi_pajak=str(version),kredit_ppn=credit)
        old,_,oldgl=create([taxed(100000),taxed(111000,'beban','termasuk')])
        assert sorted(lines(a,oldgl))==sorted([('5600',21100000,0),('1291',1100000,0),('2100',0,22200000)])
        key=uuid4();replacement=[taxed(20000),taxed(111000,'beban','termasuk'),ap(10000)]
        receipt=edit(old,replacement,key);target=UUID(receipt['pengganti'])
        assert sorted(lines(a,receipt['jurnal']))==sorted([('5600',14100000,0),('1291',220000,0),('2100',0,14320000)])
        assert lines(a,receipt['pembalik'])==[(code,credit,debit) for code,debit,credit in lines(a,oldgl)]
        before=all_rows(admin)
        admin.execute('UPDATE lajur.pajak SET aktif=false WHERE id=%s',(tax,))
        try:
            saved=all_rows(admin);assert edit(old,replacement,key)==receipt;assert all_rows(admin)==saved
            rejected(lambda:edit(target,[taxed(20000,'beban'),taxed(111000,'beban','termasuk'),ap(10000)]),allowed=('22023','P0001','P0003'))
            assert all_rows(admin)==saved
        finally:admin.execute('UPDATE lajur.pajak SET aktif=true WHERE id=%s',(tax,))
        assert all_rows(admin)==before
        next_receipt=edit(target,[taxed(20000,'beban'),taxed(111000,'beban','termasuk'),ap(10000)])
        assert sorted(lines(a,next_receipt['jurnal']))==sorted([('5600',14320000,0),('2100',0,14320000)])
        assert all(x[3]==0 for x in reports.pengakuan(a,DAY)[1])
        print('PASS accounting oracle PPN211k/11k/222k →141k/2.2k/143.2k →143.2k/0/143.2k, added item, exact old snapshot reverse, archive failure atomic and completed replay',flush=True)
        # Different supplier, expense and AP account with unchanged gross amount.
        a.execute("SELECT lajur.buat_rekening('5698','Beban koreksi sintetis','beban','debit',NULL)")
        a.execute("SELECT lajur.buat_rekening('2198','Utang koreksi sintetis','liabilitas','kredit',NULL)")
        supplier=uuid4()
        a.execute("SELECT lajur.simpan_kontak(%s,0,ARRAY['pemasok'],'Pemasok koreksi sintetis','','','','',%s,'',true)",(supplier,Jsonb({'akun_utang':'2198'})))
        source,_,_=create([ap(50000)])
        changed=[dict(ap(50000,akun_beban='5698'),penerima=str(supplier))]
        event=edit(source,changed)
        assert sorted(lines(a,event['jurnal']))==sorted([('5698',5000000,0),('2198',0,5000000)])
        own=[x for x in reports.pengakuan(a,DAY)[0] if str(x[2])==event['pengganti']]
        assert len(own)==1 and own[0][0]==supplier and own[0][6]=='2198' and own[0][10]==5000000,own
        assert all(x[3]==0 for x in reports.pengakuan(a,DAY)[1])
        print('PASS same total with changed supplier/expense/AP; subledger account and full control reconcile',flush=True)
        clean,_,_=create([ap(10000)])
        before=all_rows(admin)
        admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s AND %s BETWEEN awal AND akhir',(tenant,DAY))
        try:
            closed=all_rows(admin);assert not domain.info(a,clean)['boleh_ubah']
            rejected(lambda:edit(clean,[ap(9000)]));assert all_rows(admin)==closed
        finally:admin.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s AND %s BETWEEN awal AND akhir',(tenant,DAY))
        assert all_rows(admin)==before
        admin.execute("UPDATE lajur.rekening SET aktif=false WHERE perusahaan_id=%s AND kode='5600'",(tenant,))
        try:
            archived=all_rows(admin);assert not domain.info(a,clean)['boleh_ubah']
            rejected(lambda:edit(clean,[ap(9000)]));assert all_rows(admin)==archived
        finally:admin.execute("UPDATE lajur.rekening SET aktif=true WHERE perusahaan_id=%s AND kode='5600'",(tenant,))
        assert all_rows(admin)==before
        print('PASS period/account closed after view denies correction atomically; exact original fixture values restored',flush=True)
        def race(actions):
            barrier=Barrier(2)
            def run(fn):
                with limited('a') as c:
                    c.execute("SET statement_timeout='8s'");barrier.wait(timeout=5)
                    try:return ('ok',fn(c))
                    except psycopg.Error as exc:return ('error',exc.sqlstate)
            with ThreadPoolExecutor(max_workers=2) as pool:return list(pool.map(run,actions))
        doc,_,_=create([ap(20000)]);samekey=uuid4();args=(doc,1,samekey,'EDIT-EDGE-SYNTHETIC',Jsonb([ap(19000)]),'Perbaikan edge sintetis')
        results=race([lambda c:c.execute(CALL,args).fetchone()[0]]*2)
        assert all(x[0]=='ok' for x in results) and results[0][1]==results[1][1],results
        assert admin.execute('SELECT count(*) FROM lajur.koreksi_dokumen_biaya WHERE asal_id=%s',(doc,)).fetchone()==(1,)
        print('PASS concurrent identical key returns one immutable receipt and successor',flush=True)
        doc,_,_=create([ap(20000)]);parent=uuid4();draft=uuid4()
        a.execute("INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(%s,%s,%s,'Jurnal sintetis collision',%s)",(draft,tenant,actor,Jsonb([dict(akun='5600',debit=100,kredit=0),dict(akun='2100',debit=0,kredit=100)])))
        results=race([lambda c:c.execute(CALL,(doc,1,parent,'EDIT-EDGE-SYNTHETIC',Jsonb([ap(19000)]),'Perbaikan edge sintetis')).fetchone()[0],lambda c:c.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(draft,DAY,parent)).fetchone()[0]])
        assert [x[0] for x in results].count('ok')==1 and [x[1] for x in results if x[0]=='error']==['P0003'],results
        print('PASS concurrent correction parent vs canonical journal key has exactly one winner without deadlock',flush=True)
        doc,_,_=create([ap(20000)])
        results=race([lambda c:c.execute(CALL,(doc,1,uuid4(),'EDIT-EDGE-SYNTHETIC',Jsonb([ap(19000)]),'Perbaikan edge sintetis')).fetchone()[0],lambda c:c.execute("SELECT lajur.bayar_item_biaya(%s,1::smallint,%s,%s,'1110',100)",(doc,uuid4(),DAY)).fetchone()[0]])
        assert [x[0] for x in results].count('ok')==1 and [x[1] for x in results if x[0]=='error']==['P0003'],results
        assert admin.execute('SELECT (SELECT count(*) FROM lajur.koreksi_dokumen_biaya WHERE asal_id=%s)+(SELECT count(*) FROM lajur.pembayaran_item_biaya WHERE dokumen_id=%s)',(doc,doc)).fetchone()==(1,)
        print('PASS edit vs payment race has one winner; no payment moved to replacement',flush=True)

if __name__=='__main__':checks()
