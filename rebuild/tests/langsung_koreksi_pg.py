"""Synthetic0017 all-cash ledger oracle and focused AP/mixed regression; never a full suite."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch
from uuid import UUID,uuid4
import os
from psycopg.types.json import Jsonb
import psycopg
from biaya_terutang_pg import settings,limited,fid
from kontak_pg import base,real
from koreksi_dokumen_pg import all_rows,lines,rejected,DAY,CALL,ap
from test_dokumen_biaya import item
from app import dokumen_biaya_koreksi as domain,dokumen_biaya_koreksi_gate as gate,dokumen_biaya_langsung_gate as direct,dokumen_biaya_preview as preview,dokumen_biaya_laporan as reports
PAY="SELECT lajur.bayar_item_biaya(%s,1::smallint,%s,%s,'1110',%s)"


def checks():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15440'
    with settings(),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
        assert gate.ready(a) and direct.ready(a) and direct.ready(b)
        for code in ('1131','1132'):
            assert a.execute('SELECT count(*) FROM lajur.rekening WHERE kode=%s',(code,)).fetchone()==(0,),'Inspect prior seed; do not repeat test blindly'
            a.execute("SELECT lajur.buat_rekening(%s,%s,'aset','debit','1100')",(code,'Bank sintetis0017 '+code))
        people=[fid('pemasok-a'),uuid4(),uuid4()]
        for no,person in enumerate(people[1:],2):
            a.execute("SELECT lajur.simpan_kontak(%s,0,ARRAY['pemasok'],'Penerima sintetis0017 '||%s::text,'','','','','{}'::jsonb,'',true)",(person,no))
        tax,version=uuid4(),uuid4()
        a.execute("SELECT lajur.tambah_versi_pajak(%s,0,%s,'PPN0017 sintetis11','beli',%s,'2026-07-01',NULL,'terutang',11,'umum',1,1,'1291','https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021','Fixture sintetis',false)",(tax,'DIR-'+tax.hex[:8].upper(),version))
        def cash(amount,person=people[0],bank='1131',account='5600',taxmode='tanpa_pajak',credit=''):
            return item(person,jumlah=str(amount),akun_beban=account,akun_kas=bank,mode_bayar='langsung',jatuh_tempo='',mode_pajak=taxmode,versi_pajak=str(version) if taxmode!='tanpa_pajak' else '',kredit_ppn=credit)
        def create(rows):
            doc=uuid4();a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'DIRECT0017',%s)",(doc,uuid4(),DAY,Jsonb(rows)))
            journal=a.execute('SELECT lajur.posting_multibaris_biaya(%s,1,%s)',(doc,uuid4())).fetchone()[0];return doc,journal
        def edit(doc,rows,key=None):return a.execute(CALL,(doc,1,key or uuid4(),'DIRECT0017',Jsonb(rows),'Perbaikan nominal akun rekening sintetis')).fetchone()[0]
        original=[cash(100000,taxmode='belum_termasuk',credit='masukan'),cash(75000,people[1],'1132','5500')]
        source,journal=create(original);source_gl=lines(a,journal);old_doc=a.execute('SELECT to_jsonb(d) FROM lajur.draf_dokumen_biaya d WHERE id=%s',(source,)).fetchone()[0]
        assert sorted(source_gl)==sorted([('5600',10000000,0),('5500',7500000,0),('1291',1100000,0),('1131',0,11100000),('1132',0,7500000)])
        meta=domain.info(a,source);assert meta['semua_langsung'] and meta['boleh_ubah'] and not meta['item_kas'] and not meta['item_bayar']
        replacement=[cash(88800,people[2],'1132','5400','termasuk','masukan'),cash(50000,people[1],'1131','5500'),cash(20000,people[0],'1131','5600','belum_termasuk','beban')]
        result,_=preview.hitung(a,dict(nomor=meta['nomor_akar'],tanggal=DAY.isoformat(),referensi='DIRECT0017',items=replacement));assert (result.total,result.dibayar,result.terutang)==(16100000,16100000,0)
        before_j=a.execute('SELECT count(*) FROM lajur.jurnal').fetchone()[0];before_pay=admin.execute('SELECT count(*) FROM lajur.pembayaran_item_biaya').fetchone()
        key=uuid4();event=edit(source,replacement,key);target=UUID(event['pengganti'])
        expected=[('5400',8000000,0),('5500',5000000,0),('5600',2220000,0),('1291',880000,0),('1131',0,7220000),('1132',0,8880000)]
        assert sorted(lines(a,event['jurnal']))==sorted(expected)==sorted((x.akun,x.debit,x.kredit) for x in result.jurnal)
        assert lines(a,event['pembalik'])==[(account,c,d) for account,d,c in source_gl]
        assert a.execute('SELECT count(*) FROM lajur.jurnal').fetchone()[0]==before_j+2
        assert admin.execute('SELECT count(*) FROM lajur.pembayaran_item_biaya').fetchone()==before_pay
        assert a.execute('SELECT to_jsonb(d) FROM lajur.draf_dokumen_biaya d WHERE id=%s',(source,)).fetchone()[0]==old_doc and lines(a,journal)==source_gl
        assert a.execute('SELECT count(*) FROM lajur.reservasi_koreksi_dokumen_biaya WHERE koreksi_id=%s',(event['id'],)).fetchone()==(4,)
        assert a.execute('SELECT bool_and(jangkar_dokumen_id=dokumen_id AND jangkar_urutan=urutan) FROM lajur.jangkar_item_biaya WHERE dokumen_id=%s',(target,)).fetchone()==(True,)
        assert not reports.pengakuan(a,DAY)[0] or not any(r[2]==target for r in reports.pengakuan(a,DAY)[0])
        print('PASS independent186k→161k two-bank/three-recipient/PPN oracle: reverse exact, bankA+38.8k/B-13.8k, expense-22.8k/inputVAT-2.2k, AP0,2journals/4keys/SELFanchors and original immutable',flush=True)
        before=all_rows(admin);assert edit(source,replacement,key)==event
        rejected(lambda:edit(source,[cash(1)],key));rejected(lambda:edit(source,replacement));rejected(lambda:b.execute(CALL,(source,1,uuid4(),'DIRECT0017',Jsonb(replacement),'Alasan perusahaan lain')))
        assert all_rows(admin)==before
        second=edit(target,[cash(40000,people[2],'1132','5400')]);assert second['versi']==3 and second['akar']==str(source)
        assert domain.info(a,UUID(second['pengganti']))['boleh_ubah']
        print('PASS replay/conflict/stale/tenant no writes; second edit removes/reorders source rows and retains logical root with SELF anchors',flush=True)
        clean,clean_j=create([cash(100)])
        for invalid in ([ap(10)],[cash(1)]*41,[dict(cash(10),akun_kas='99999')]):
            before=all_rows(admin);rejected(lambda:edit(clean,invalid));assert all_rows(admin)==before
        admin.execute("CREATE FUNCTION lajur.qa_fail_direct_reservation() RETURNS trigger LANGUAGE plpgsql AS $$BEGIN RAISE EXCEPTION 'Synthetic direct final phase failure'; END$$")
        admin.execute('CREATE TRIGGER qa_fail_direct_reservation BEFORE INSERT ON lajur.reservasi_koreksi_dokumen_biaya FOR EACH STATEMENT EXECUTE FUNCTION lajur.qa_fail_direct_reservation()')
        try:
            before=all_rows(admin);rejected(lambda:edit(clean,[cash(50)]));assert all_rows(admin)==before and lines(a,clean_j)
        finally:
            admin.execute('DROP TRIGGER qa_fail_direct_reservation ON lajur.reservasi_koreksi_dokumen_biaya');admin.execute('DROP FUNCTION lajur.qa_fail_direct_reservation()')
        print('PASS cash→AP/41items/badbank rejected; failure after reversal+replacement rolls all business data back',flush=True)
        before=all_rows(admin);actor_company=a.execute('SELECT perusahaan_id FROM lajur.konteks()').fetchone()[0]
        periods=admin.execute('SELECT id,terbuka FROM lajur.periode WHERE perusahaan_id=%s',(actor_company,)).fetchall()
        try:
            admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s',(actor_company,));closed=all_rows(admin);rejected(lambda:edit(clean,[cash(60)]));assert all_rows(admin)==closed
            assert edit(source,replacement,key)==event
        finally:
            for ident,opened in periods:admin.execute('UPDATE lajur.periode SET terbuka=%s WHERE id=%s',(opened,ident))
        assert all_rows(admin)==before
        print('PASS closed original period denies new edit atomically; completed receipt replays; period values restored exactly',flush=True)
        race,_=create([cash(100)]);barrier=Barrier(2)
        def racing(i):
            with limited('a') as c:
                c.execute("SET statement_timeout='8s'");barrier.wait(timeout=5)
                try:return 'ok',c.execute(CALL,(race,1,uuid4(),'DIRECT0017',Jsonb([cash(50+i)]),'Koreksi konkuren sintetis')).fetchone()[0]
                except psycopg.Error as exc:return 'error',exc.sqlstate
        with ThreadPoolExecutor(max_workers=2) as pool:out=list(pool.map(racing,(0,1)))
        assert sum(x[0]=='ok' for x in out)==1 and all(x[1]=='P0003' for x in out if x[0]=='error'),out
        print('PASS concurrent allcash edits serialize one winner/no branch',flush=True)
        paid,_=create([ap(111000),ap(111000)]);payment=a.execute(PAY,(paid,uuid4(),DAY+timedelta(days=1),3000000)).fetchone()[0]
        original_payment=admin.execute('SELECT to_jsonb(p) FROM lajur.pembayaran_item_biaya p WHERE jurnal_id=%s',(payment,)).fetchone()[0]
        before=all_rows(admin);rejected(lambda:edit(paid,[ap(20000),ap(111000)]));assert all_rows(admin)==before
        part=edit(paid,[ap(50000),ap(111000)]);leaf=UUID(part['pengganti']);assert sum(r[-1] for r in reports.pengakuan(a,DAY+timedelta(days=1))[0] if r[2]==leaf)==13100000
        assert admin.execute('SELECT to_jsonb(p) FROM lajur.pembayaran_item_biaya p WHERE jurnal_id=%s',(payment,)).fetchone()[0]==original_payment
        full,_=create([ap(10)]);a.execute(PAY,(full,uuid4(),DAY+timedelta(days=1),1000));before=all_rows(admin);rejected(lambda:edit(full,[ap(20)]));assert all_rows(admin)==before and not domain.info(a,full)['boleh_ubah']
        mixed,_=create([cash(111000),ap(111000)]);before=all_rows(admin);rejected(lambda:edit(mixed,[cash(110000),ap(50000)]));assert all_rows(admin)==before
        valid=edit(mixed,[cash(111000),ap(50000)]);assert valid['versi']==2
        assert all(r[-1]==0 for r in reports.pengakuan(a,DAY+timedelta(days=1))[1])
        print('PASS regression AP A20<paid30 denied/B unchanged, validA50→AP131 anchor immutable; APfullypaid stillblocked; mixedcashlock preserved and validAP edit/control0',flush=True)

if __name__=='__main__':checks()
