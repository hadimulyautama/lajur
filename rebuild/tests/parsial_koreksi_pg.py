"""Targeted anchor/correction oracles in the identity-guarded synthetic0016 lab only."""
from datetime import timedelta
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import UUID,uuid4
import os
import psycopg
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real
from koreksi_dokumen_pg import ap,all_rows,lines,rejected,DAY,CALL
from app import dokumen_biaya_gate as base_gate,dokumen_biaya_koreksi_gate as edit_gate,dokumen_biaya_parsial_gate as gate,dokumen_biaya_koreksi as domain,dokumen_biaya_laporan as reports

FLAGS=dict(LAJUR_DOKUMEN_BIAYA_ENABLED='1',LAJUR_KOREKSI_ITEM_ENABLED='1',LAJUR_KOREKSI_DOKUMEN_ENABLED='1')
PAY="SELECT lajur.bayar_item_biaya(%s,%s::smallint,%s,%s,'1110',%s)"
REV='SELECT lajur.balik_pembayaran_item_biaya(%s,%s,%s,%s,%s)'


def checks():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15439'
    with settings(),patch.dict(os.environ,FLAGS),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
        assert base_gate.ready(a) and edit_gate.ready(a) and gate.ready(a)
        def create(rows):
            doc=uuid4();rev=a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'PARTIAL-SYNTHETIC',%s)",(doc,uuid4(),DAY,Jsonb(rows))).fetchone()[0]
            j=a.execute('SELECT lajur.posting_multibaris_biaya(%s,%s,%s)',(doc,rev,uuid4())).fetchone()[0]
            return doc,j
        def edit(doc,rows,key=None):return a.execute(CALL,(doc,1,key or uuid4(),'PARTIAL-SYNTHETIC',Jsonb(rows),'Perbaikan partial sintetis')).fetchone()[0]
        def view(doc):return a.execute('SELECT urutan,jumlah,dibayar,minimum_bruto,jangkar_dokumen_id FROM lajur.item_biaya_terbaca WHERE dokumen_id=%s ORDER BY urutan',(doc,)).fetchall()
        source,j=create([ap(111000),ap(111000)]);old_gl=lines(a,j);key=uuid4();paykey=uuid4();pday=DAY+timedelta(days=1)
        payment=a.execute(PAY,(source,1,paykey,pday,3000000)).fetchone()[0]
        original=admin.execute('SELECT to_jsonb(p) FROM lajur.pembayaran_item_biaya p WHERE jurnal_id=%s',(payment,)).fetchone()[0]
        before=all_rows(admin);rejected(lambda:edit(source,[ap(20000),ap(111000)]));rejected(lambda:edit(source,[ap(50000)]));assert all_rows(admin)==before
        assert view(source)[1][1:3]==(11100000,0)
        print('PASS A111/B111 paid30A -> A20 rejected atomically; B/payment/all business hashes unchanged',flush=True)
        receipt=edit(source,[ap(50000),ap(111000)],key);target=UUID(receipt['pengganti'])
        assert lines(a,receipt['pembalik'])==[(acct,c,d) for acct,d,c in old_gl]
        assert sorted(lines(a,receipt['jurnal']))==sorted([('5600',16100000,0),('2100',0,16100000)])
        assert view(target)[0][1:]==(5000000,3000000,3000000,source)
        assert view(target)[1][1:]==(11100000,0,0,target)
        assert admin.execute('SELECT to_jsonb(p) FROM lajur.pembayaran_item_biaya p WHERE jurnal_id=%s',(payment,)).fetchone()[0]==original
        assert domain.info(a,target)['boleh_ubah'] and domain.info(a,source)['pengganti']==target
        at_origin=[x for x in reports.pengakuan(a,DAY)[0] if x[2]==target];at_paid=[x for x in reports.pengakuan(a,pday)[0] if x[2]==target]
        assert sum(x[-1] for x in at_origin)==16100000 and sum(x[-1] for x in at_paid)==13100000
        assert all(x[-1]==0 for x in reports.pengakuan(a,pday)[1])
        before=all_rows(admin);assert edit(source,[ap(50000),ap(111000)],key)==receipt
        assert a.execute(PAY,(source,1,paykey,pday,3000000)).fetchone()[0]==payment
        rejected(lambda:edit(source,[ap(50001),ap(111000)],key));rejected(lambda:a.execute(PAY,(source,1,uuid4(),pday,1)))
        assert all_rows(admin)==before
        assert b.execute('SELECT * FROM lajur.item_biaya_terbaca WHERE dokumen_id=%s',(target,)).fetchall()==[]
        print('PASS valid A50/B111 reverse222/new161, payment anchor unchanged, AP161->131 cutoff, control0, replay/stale/tenant',flush=True)
        extra=a.execute(PAY,(target,1,uuid4(),pday+timedelta(days=1),1000000)).fetchone()[0]
        assert view(target)[0][2:4]==(4000000,4000000)
        reverse=a.execute(REV,(target,payment,uuid4(),pday+timedelta(days=2),'Balik pembayaran sintetis')).fetchone()[0]
        assert sorted(lines(a,reverse))==sorted([('1110',3000000,0),('2100',0,3000000)])
        assert view(target)[0][2:4]==(1000000,4000000)
        before=all_rows(admin);rejected(lambda:edit(target,[ap(35000),ap(111000)]));assert all_rows(admin)==before
        assert sum(x[-1] for x in reports.pengakuan(a,pday+timedelta(days=2))[0] if x[2]==target)==15100000
        assert all(x[-1]==0 for x in reports.pengakuan(a,pday+timedelta(days=2))[1])
        print('PASS payment after correction remains original anchor; reverse original30 restores AP151, peak40 blocks A35, cutoff/control0',flush=True)
        # Same-day grouping and future history are both intentional, not current-net heuristics.
        future,_=create([ap(111000),ap(111000)])
        pp=a.execute(PAY,(future,1,uuid4(),DAY+timedelta(days=10),10000000)).fetchone()[0]
        a.execute(REV,(future,pp,uuid4(),DAY+timedelta(days=20),'Balik untuk uji timeline'))
        a.execute(PAY,(future,1,uuid4(),DAY+timedelta(days=30),2000000))
        assert view(future)[0][2:4]==(2000000,10000000)
        before=all_rows(admin);rejected(lambda:edit(future,[ap(80000),ap(111000)]));assert all_rows(admin)==before
        same,_=create([ap(111000),ap(111000)]);sp=a.execute(PAY,(same,1,uuid4(),pday,10000000)).fetchone()[0]
        a.execute(REV,(same,sp,uuid4(),pday,'Balik hari sama sintetis'));a.execute(PAY,(same,1,uuid4(),pday+timedelta(days=1),2000000))
        assert view(same)[0][2:4]==(2000000,2000000);assert edit(same,[ap(80000),ap(111000)])['versi']==2
        print('PASS future peak100 blocks80 after reversal/net20; same-day net0 then20 permits80',flush=True)
        # Existing draft key is not a free payment/reversal key.
        dk=uuid4();a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'',%s)",(uuid4(),dk,DAY,Jsonb([ap(10)])))
        before=all_rows(admin);rejected(lambda:a.execute(PAY,(target,1,dk,pday+timedelta(days=3),1)))
        rejected(lambda:a.execute(REV,(target,extra,dk,pday+timedelta(days=3),'Benturan key draft')));assert all_rows(admin)==before
        # New compound request after DOC must reject before acquiring/waiting it.
        with a.transaction():
            doc=uuid4();a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'',%s)",(doc,uuid4(),DAY,Jsonb([ap(10)])))
            try:
                with a.transaction():a.execute('SELECT lajur.posting_multibaris_biaya(%s,1,%s)',(doc,uuid4()))
            except psycopg.Error as exc:assert exc.sqlstate=='22023'
            else:raise AssertionError('Late compound request was accepted')
        print('PASS draft-key collision rejected for PAY/REV; un-prelocked compound request rejected before wait',flush=True)
        # All-paid document remains explicit unsupported while reversal is still possible.
        full,_=create([ap(10)]);fullpay=a.execute(PAY,(full,1,uuid4(),pday,1000)).fetchone()[0]
        assert not domain.info(a,full)['boleh_ubah'] and 'lunas' in domain.info(a,full)['alasan_blokir']
        before=all_rows(admin);rejected(lambda:edit(full,[ap(20)]));assert all_rows(admin)==before
        a.execute(REV,(full,fullpay,uuid4(),pday,'Buka kembali contoh lunas'));assert domain.info(a,full)['boleh_ubah']
        rejected(lambda:a.execute('SELECT * FROM lajur.item_dokumen_biaya'),('42501',));rejected(lambda:a.execute('SELECT * FROM lajur.pembayaran_item_biaya'),('42501',))
        print('PASS full-paid Edit blocked; reversal from current leaf works; raw base SELECT denied',flush=True)
        race,_=create([ap(111000),ap(111000)]);a.execute(PAY,(race,1,uuid4(),pday,3000000));barrier=Barrier(2)
        def racing(which):
            with limited('a') as conn:
                conn.execute("SET statement_timeout='8s'");barrier.wait(timeout=5)
                try:
                    q=conn.execute(CALL,(race,1,uuid4(),'PARTIAL-SYNTHETIC',Jsonb([ap(50000),ap(111000)]),'Perbaikan partial sintetis')) if which==0 else conn.execute(PAY,(race,1,uuid4(),pday,6000000))
                    return 'ok',q.fetchone()[0]
                except psycopg.Error as exc:return 'error',exc.sqlstate
        with ThreadPoolExecutor(max_workers=2) as pool:out=list(pool.map(racing,(0,1)))
        assert sum(x[0]=='ok' for x in out)==1,out
        assert all(x[1]=='P0003' for x in out if x[0]=='error'),out
        print('PASS partial edit versus new payment serializes one valid winner without overpayment or branch',flush=True)

if __name__=='__main__':checks()
