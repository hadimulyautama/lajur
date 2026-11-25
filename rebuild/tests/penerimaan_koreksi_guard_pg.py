"""Adversarial targeted checks on the guarded disposable local receipt fixture."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID,uuid4
import psycopg
from app import faktur_jasa,penerimaan_koreksi_gate as gate
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real
from penerimaan_koreksi_pg import document,correct,snapshot,balance,receive,lines,counts,A_DAY,B_DAY,rejects


def run():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15444'
    out=Path(os.environ['LAJUR_RECEIPT_TEST_BASE']);owner=json.loads((out/'owner-oracle.json').read_text());service=UUID(owner['service'])
    with settings(),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
        tenant=a.execute('SELECT perusahaan_id FROM lajur.konteks()').fetchone()[0]
        version=a.execute("SELECT v.id FROM lajur.versi_pajak v JOIN lajur.pajak p ON(p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id) WHERE p.aktif AND p.arah='jual' AND v.mulai<=%s AND (v.sampai IS NULL OR v.sampai>=%s) AND v.perlakuan='terutang' AND v.tarif=12 AND v.metode='nilai_lain' AND v.pembilang=11 AND v.penyebut=12 LIMIT 1",(A_DAY,A_DAY)).fetchone()
        if not version:
            cat,vid=uuid4(),uuid4()
            a.execute("SELECT lajur.tambah_versi_pajak(%s,0,%s,'PPN jual sintetis19','jual',%s,'2026-01-01',NULL,'terutang',12,'nilai_lain',11,12,'2291','https://jdih.kemenkeu.go.id/dok/pmk-131-tahun-2024','Konfigurasi sintetis',false)",(cat,'QA19-'+cat.hex[:12],vid))
            version=(vid,)
        for bank,amount,wanted in [('1120',40000000,61000000),('1130',30000000,71000000)]:
            doc,j,pa,pb=document(a,service,items=[dict(produk=str(service),rev='1',qty='1',harga='1000000',mode_ppn='belum_termasuk',versi_ppn=str(version[0]))])
            before=lines(a,j);assert sum(x[2] for x in before if x[0]=='2291')==11000000,before
            s,fp=snapshot(a,doc,pa);correct(a,doc,pa,uuid4(),fp,bank,amount);assert balance(a,doc)==wanted and lines(a,j)==before
        doc,j,pa,pb=document(a,service);s,fp=snapshot(a,doc,pa)
        rejects(a,admin,correct,doc,pa,uuid4(),fp,'1200',30000000)
        rejects(a,admin,correct,doc,pa,uuid4(),fp,'1130',0)
        rejects(a,admin,correct,doc,pa,uuid4(),fp,'1130',90000001)
        old_key=admin.execute("SELECT permintaan_id FROM lajur.audit_faktur_jasa WHERE faktur_id=%s AND aksi='draf'",(doc,)).fetchone()[0]
        rejects(a,admin,correct,doc,pa,old_key,fp)
        # Inject failure after nested mirror/replacement posting: the whole request rolls back.
        admin.execute("CREATE FUNCTION public.lajur_qa_receipt_fail19() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic final-step failure'; END $$")
        try:
            admin.execute('CREATE TRIGGER qa_final_failure AFTER INSERT ON lajur.koreksi_penerimaan_jasa FOR EACH ROW EXECUTE FUNCTION public.lajur_qa_receipt_fail19()')
            rejects(a,admin,correct,doc,pa,uuid4(),fp)
            assert balance(a,doc)==50000000
        finally:
            admin.execute('DROP TRIGGER IF EXISTS qa_final_failure ON lajur.koreksi_penerimaan_jasa');admin.execute('DROP FUNCTION public.lajur_qa_receipt_fail19()')
        # Closed source period rejects a new correction; completed replay still succeeds.
        key=uuid4();new=correct(a,doc,pa,key,fp)
        periods=admin.execute('SELECT id,terbuka FROM lajur.periode WHERE perusahaan_id=%s AND awal<=%s AND akhir>=%s',(tenant,A_DAY,A_DAY)).fetchall()
        assert periods
        try:
            admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s AND awal<=%s AND akhir>=%s',(tenant,A_DAY,A_DAY))
            assert correct(a,doc,pa,key,fp)==new
            s,current=snapshot(a,doc,new);rejects(a,admin,correct,doc,new,uuid4(),current,'1130',25000000)
        finally:
            for pid,opened in periods:admin.execute('UPDATE lajur.periode SET terbuka=%s WHERE id=%s',(opened,pid))
        # Request keys cannot be reused through the ordinary receipt writer.
        for reserved, in a.execute('SELECT permintaan_id FROM lajur.reservasi_koreksi_penerimaan WHERE koreksi_id=(SELECT id FROM lajur.koreksi_penerimaan_jasa WHERE asal_id=%s)',(pa,)).fetchall():
            rejects(a,admin,receive,doc,1,B_DAY,'1130',reserved)
        # Lower privileges cannot call the writer; viewer authorization is checked at execution.
        before=counts(admin);actor=a.execute('SELECT pengguna_id FROM lajur.konteks()').fetchone()[0]
        try:
            admin.execute("UPDATE lajur.keanggotaan SET peran='viewer' WHERE(perusahaan_id,pengguna_id)=(%s,%s)",(tenant,actor))
            try:correct(a,doc,new,uuid4(),current,'1130',25000000)
            except psycopg.Error as error:assert error.sqlstate in ('P0002','42501','P0003'),error
            else:raise AssertionError('viewer must reject')
            assert counts(admin)==before
        finally:admin.execute("UPDATE lajur.keanggotaan SET peran='admin' WHERE(perusahaan_id,pengguna_id)=(%s,%s)",(tenant,actor))
        # Ordinary receipt and correction serialize on the same invoice capacity.
        doc,j,pa,pb=document(a,service);s,fp=snapshot(a,doc,pa)
        def race(kind):
            with limited('a') as c:
                try:
                    if kind=='correct':correct(c,doc,pa,uuid4(),fp,'1130',60000000)
                    else:receive(c,doc,40000000,B_DAY,'1130')
                    return 'ok'
                except psycopg.Error as e:return e.sqlstate
        with ThreadPoolExecutor(max_workers=2) as pool:result=list(pool.map(race,['correct','receive']))
        assert result.count('ok')==1 and balance(a,doc) in (30000000,10000000),result
        assert all(x[1]==x[2] and x[3]==0 for x in faktur_jasa.laporan(a,B_DAY)[2])
        assert gate.ready(admin)
        receipt=dict(result='PASS',environment='synthetic-only localhost15444/schema19',checks=['VATsnapshotRevenueUnchanged','VATbank610000','VATamount710000','badBankZeroOverCapacityRejected','draftKeyCollision','injectedFinalFailureAtomicRollback','closedPeriodNoWrite','closedPeriodCompletedReplay','namespaceReservations','viewerDenied','ordinaryReceiptCorrectionRace','GLreconciliation'])
        (out/'owner-guards.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))


if __name__=='__main__':run()
