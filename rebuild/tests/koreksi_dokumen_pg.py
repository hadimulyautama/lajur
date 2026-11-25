"""Focused synthetic SQL acceptance for unpaid-only corrections; never a full-suite launcher."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import hashlib
import os
from threading import Barrier
from uuid import UUID,uuid4
from unittest.mock import patch
import psycopg
from psycopg.types.json import Jsonb
from biaya_terutang_pg import fid,limited,settings
from kontak_pg import base,real
from test_dokumen_biaya import item

DAY=date(2026,7,12)
CALL='SELECT lajur.ubah_dokumen_biaya(%s,%s,%s,%s,%s,%s)'

def all_rows(admin):
    tables=admin.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur' ORDER BY tablename").fetchall()
    return {name:admin.execute('SELECT md5(coalesce(string_agg(v::text,\'\' ORDER BY v::text),\'\')) FROM (SELECT to_jsonb(t) v FROM lajur."'+name+'" t) q').fetchone()[0] for (name,) in tables}

def ap(amount,**kw):return item(fid('pemasok-a'),jumlah=str(amount),mode_bayar='terutang',akun_kas='',jatuh_tempo='2026-07-20',**kw)
def rejected(fn,allowed=('P0001','P0003','22023','42501')):
    try:fn()
    except psycopg.Error as error:
        assert error.sqlstate in allowed,(error.sqlstate,str(error));return error.sqlstate
    raise AssertionError('Operation unexpectedly accepted')
def lines(c,journal):return c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(journal,)).fetchall()

def checks():
    with settings(),patch.dict(os.environ,{'LAJUR_DOKUMEN_BIAYA_ENABLED':'1','LAJUR_KOREKSI_ITEM_ENABLED':'1'}),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
        assert admin.execute("SELECT current_setting('server_version_num')").fetchone()==('180007',)
        assert a.execute('SELECT current_setting(\'transaction_isolation\')').fetchone()==('read committed',)
        company,actor=a.execute('SELECT perusahaan_id,pengguna_id FROM lajur.konteks()').fetchone()
        def create(rows):
            doc=uuid4();rev=a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'EDIT-SYNTHETIC',%s)",(doc,uuid4(),DAY,Jsonb(rows))).fetchone()[0]
            journal=a.execute('SELECT lajur.posting_multibaris_biaya(%s,%s,%s)',(doc,rev,uuid4())).fetchone()[0]
            return doc,rev,journal
        def edit(doc,rev,rows,key=None):
            return a.execute(CALL,(doc,rev,key or uuid4(),'EDIT-SYNTHETIC',Jsonb(rows),'Perbaikan nilai item uji')).fetchone()[0]
        source,rev,journal=create([ap(111000),ap(111000)])
        original=a.execute('SELECT to_jsonb(d) FROM lajur.draf_dokumen_biaya d WHERE id=%s',(source,)).fetchone()[0]
        original_gl=lines(a,journal);key=uuid4();replacement=[ap(20000),ap(111000)]
        receipt=edit(source,rev,replacement,key);target=UUID(receipt['pengganti'])
        assert receipt['versi']==2 and receipt['akar']==str(source)
        assert lines(a,receipt['pembalik'])==[(code,credit,debit) for code,debit,credit in original_gl]
        assert sorted(lines(a,receipt['jurnal']))==sorted([('5600',13100000,0),('2100',0,13100000)])
        assert a.execute('SELECT to_jsonb(d) FROM lajur.draf_dokumen_biaya d WHERE id=%s',(source,)).fetchone()[0]==original
        assert a.execute('SELECT count(*) FROM lajur.reservasi_koreksi_dokumen_biaya WHERE koreksi_id=%s',(receipt['id'],)).fetchone()==(4,)
        after=all_rows(admin);assert edit(source,rev,replacement,key)==receipt;assert all_rows(admin)==after
        rejected(lambda:edit(source,rev,[ap(21000),ap(111000)],key));assert all_rows(admin)==after
        assert b.execute('SELECT id FROM lajur.koreksi_dokumen_biaya WHERE id=%s',(receipt['id'],)).fetchone() is None
        print('PASS source immutable, exact reverse GL, replacement131k, four reserved keys, receipt replay/conflict and tenant isolation',flush=True)
        # Reciprocal legacy and canonical paths must not spend any reserved phase key.
        draft=uuid4()
        a.execute("INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(%s,%s,%s,'KEY COLLISION',%s)",
                  (draft,company,actor,Jsonb([dict(akun='5600',debit=100,kredit=0),dict(akun='2100',debit=0,kredit=100)])))
        keys=a.execute('SELECT permintaan_id,tahap FROM lajur.reservasi_koreksi_dokumen_biaya WHERE koreksi_id=%s ORDER BY tahap',(receipt['id'],)).fetchall()
        for reserved,phase in keys:
            before=all_rows(admin)
            rejected(lambda:a.execute('SELECT lajur.posting_draf(%s,1,%s,%s)',(draft,DAY,reserved)))
            assert all_rows(admin)==before,phase
            rejected(lambda:a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'',%s)",(uuid4(),reserved,DAY,Jsonb([ap(100)]))))
            assert all_rows(admin)==before,phase
        print('PASS all four correction keys blocked reciprocally by legacy draft and canonical journal posting',flush=True)
        # Second edit is only on the leaf; old receipt must still replay after leaf replacement.
        next_receipt=edit(target,1,[ap(21000),ap(111000)])
        assert next_receipt['versi']==3 and next_receipt['akar']==str(source)
        before=all_rows(admin);rejected(lambda:edit(source,rev,replacement));assert edit(source,rev,replacement,key)==receipt;assert all_rows(admin)==before
        rejected(lambda:a.execute('SELECT lajur.bayar_item_biaya(%s,1::smallint,%s,%s,\'1110\',100)',(target,uuid4(),DAY)))
        assert all_rows(admin)==before
        print('PASS second correction follows leaf, stale source/payment denied, original receipt still replays after supersession',flush=True)
        # Item A allocation cannot be covered by item B, and reversal does not erase history.
        paid,paid_rev,paid_gl=create([ap(111000),ap(111000)])
        payment=a.execute("SELECT lajur.bayar_item_biaya(%s,1::smallint,%s,%s,'1110',3000000)",(paid,uuid4(),DAY)).fetchone()[0]
        before=all_rows(admin);rejected(lambda:edit(paid,paid_rev,[ap(20000),ap(111000)]));assert all_rows(admin)==before
        assert a.execute('SELECT urutan,sum(jumlah) FROM lajur.pembayaran_item_biaya WHERE dokumen_id=%s GROUP BY urutan',(paid,)).fetchall()==[(1,3000000)]
        a.execute('SELECT lajur.balik_pembayaran_item_biaya(%s,%s,%s,%s,%s)',(paid,payment,uuid4(),DAY,'Pembayaran uji dibalik'))
        before=all_rows(admin);rejected(lambda:edit(paid,paid_rev,[ap(20000),ap(111000)]));assert all_rows(admin)==before
        cash=a.execute("SELECT d.id,d.revisi FROM lajur.draf_dokumen_biaya d WHERE EXISTS(SELECT FROM lajur.item_dokumen_biaya i WHERE i.dokumen_id=d.id AND i.mode_bayar='langsung') AND NOT EXISTS(SELECT FROM lajur.pembayaran_item_biaya p WHERE p.dokumen_id=d.id) LIMIT 1").fetchone()
        rejected(lambda:edit(cash[0],cash[1],[ap(100)]));assert all_rows(admin)==before
        print('PASS per-item A111k/B111k paid30kA cannot becomeA20k/B111k; reversed history and cash/mixed sources remain blocked',flush=True)
        # Failure after reversal must roll back all business rows and document numbering.
        clean,clean_rev,_=create([ap(100000)])
        before=all_rows(admin);rejected(lambda:edit(clean,clean_rev,[ap(50000,akun_beban='99999')]))
        assert all_rows(admin)==before
        admin.execute("CREATE FUNCTION lajur.qa_fail_correction_reservation() RETURNS trigger LANGUAGE plpgsql AS $$BEGIN RAISE EXCEPTION 'Injected reservation failure'; END$$")
        admin.execute('CREATE TRIGGER qa_fail_correction_reservation BEFORE INSERT ON lajur.reservasi_koreksi_dokumen_biaya FOR EACH STATEMENT EXECUTE FUNCTION lajur.qa_fail_correction_reservation()')
        try:
            before=all_rows(admin);rejected(lambda:edit(clean,clean_rev,[ap(50000)]));assert all_rows(admin)==before
        finally:
            admin.execute('DROP TRIGGER qa_fail_correction_reservation ON lajur.reservasi_koreksi_dokumen_biaya');admin.execute('DROP FUNCTION lajur.qa_fail_correction_reservation()')
        print('PASS failure after reversal and after replacement/lineage leaves all business rows unchanged; audit sequence gaps permitted',flush=True)
        with real(**dict(base,user='lajur_pilot_a',password='synthetic-only-role-a-222')) as rr:
            rr.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            rejected(lambda:rr.execute(CALL,(clean,clean_rev,uuid4(),'EDIT-SYNTHETIC',Jsonb([ap(50000)]),'Perbaikan nilai item uji')),allowed=('22023',))
        print('PASS REPEATABLE READ new correction rejected',flush=True)
        # Two concurrent new corrections cannot branch the same source.
        race,race_rev,_=create([ap(111000),ap(111000)]);barrier=Barrier(2)
        def racing(which):
            with limited('a') as connection:
                connection.execute("SET statement_timeout='8s'");barrier.wait(timeout=5)
                try:return ('ok',connection.execute(CALL,(race,race_rev,uuid4(),'EDIT-SYNTHETIC',Jsonb([ap(20000+which),ap(111000)]),'Perbaikan nilai item uji')).fetchone()[0])
                except psycopg.Error as error:return ('error',error.sqlstate)
        with ThreadPoolExecutor(max_workers=2) as pool:outcomes=list(pool.map(racing,(0,1)))
        assert [x[0] for x in outcomes].count('ok')==1,outcomes
        assert [x[1] for x in outcomes if x[0]=='error']==['P0003'],outcomes
        print('PASS concurrent edits produce one successor and no branch',flush=True)

if __name__=='__main__':checks()
