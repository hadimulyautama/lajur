"""Narrow synthetic SQL/API oracles for unchanged cash and unpaid AP correction."""
from datetime import timedelta
from importlib import reload
import os
from threading import Barrier
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import UUID,uuid4
import psycopg
from psycopg.types.json import Jsonb
from fastapi.testclient import TestClient
from biaya_terutang_pg import settings,limited,fid
from kontak_pg import base,real,origin
from produk_pg import expect,submit
from test_dokumen_biaya import item
from test_pajak_stream import Markup
from koreksi_dokumen_pg import DAY,CALL,ap,lines,all_rows,rejected
from app import main,dokumen_biaya_koreksi as domain,dokumen_biaya_campuran_gate as gate,dokumen_biaya_koreksi_gate as parent_gate,dokumen_biaya_laporan as reports


def checks():
    flags=dict(LAJUR_DOKUMEN_BIAYA_ENABLED='1',LAJUR_KOREKSI_ITEM_ENABLED='1',LAJUR_FAKTUR_JASA_ENABLED='1',LAJUR_PPN_FAKTUR_JASA_ENABLED='1',LAJUR_KOREKSI_DOKUMEN_ENABLED='1')
    with settings(),patch.dict(os.environ,flags),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
        assert gate.installed(a) and gate.ready(a) and parent_gate.ready(a)
        tenant=a.execute('SELECT perusahaan_id FROM lajur.konteks()').fetchone()[0]
        def cash(amount=111000,**kw):return item(fid('pemasok-a'),jumlah=str(amount),**kw)
        def create(rows):
            doc=uuid4();rev=a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'MIX-NEW-SYNTHETIC',%s)",(doc,uuid4(),DAY,Jsonb(rows))).fetchone()[0]
            journal=a.execute('SELECT lajur.posting_multibaris_biaya(%s,%s,%s)',(doc,rev,uuid4())).fetchone()[0]
            return doc,journal
        def edit(doc,rows,key=None):return a.execute(CALL,(doc,1,key or uuid4(),'MIX-NEW-SYNTHETIC',Jsonb(rows),'Koreksi campuran sintetis')).fetchone()[0]
        source,journal=create([cash(),ap(111000)])
        original=a.execute('SELECT to_jsonb(d) FROM lajur.draf_dokumen_biaya d WHERE id=%s',(source,)).fetchone()[0]
        before_gl=lines(a,journal);key=uuid4();target_rows=[cash(),ap(20000),ap(10000)]
        receipt=edit(source,target_rows,key);target=UUID(receipt['pengganti'])
        assert lines(a,receipt['pembalik'])==[(code,credit,debit) for code,debit,credit in before_gl]
        assert sorted(lines(a,receipt['jurnal']))==sorted([('5600',14100000,0),('1110',0,11100000),('2100',0,3000000)])
        assert a.execute('SELECT to_jsonb(d) FROM lajur.draf_dokumen_biaya d WHERE id=%s',(source,)).fetchone()[0]==original
        assert domain.info(a,target)['boleh_ubah']
        snapshot=all_rows(admin);assert edit(source,target_rows,key)==receipt;assert all_rows(admin)==snapshot
        assert b.execute('SELECT id FROM lajur.koreksi_dokumen_biaya WHERE id=%s',(receipt['id'],)).fetchone() is None
        assert all(x[3]==0 for x in reports.pengakuan(a,DAY)[1])
        print('PASS mixed222k → cash111k/AP30k with added AP, exact source reverse and replacement, immutable source, replay/tenant/control',flush=True)
        # Every rejection below may reach both postings; all business rows and number counters must roll back.
        invalids=[ [cash(110000),ap(20000),ap(10000)],
                   [cash(111000,akun_kas='1130'),ap(20000),ap(10000)],
                   [dict(cash(),penerima=str(fid('pelanggan-a'))),ap(20000),ap(10000)],
                   [ap(20000),cash(),ap(10000)],
                   [cash(),cash(20000),ap(10000)],
                   [cash(),ap(20000)],
                   [cash(),cash(20000),cash(10000)] ]
        for rows in invalids:
            saved=all_rows(admin);rejected(lambda:edit(target,rows));assert all_rows(admin)==saved
        print('PASS changed cash gross/account/recipient/position, added cash/AP-to-cash, removed original and no-AP targets all atomic',flush=True)
        # Equal total cash across TWO accounts cannot hide per-item/account mutation.
        twin,_=create([cash(111000),cash(222000,akun_kas='1130'),ap(10000)])
        saved=all_rows(admin)
        rejected(lambda:edit(twin,[cash(222000),cash(111000,akun_kas='1130'),ap(10000)]));assert all_rows(admin)==saved
        print('PASS equal combined cash total still rejects shifting value across two original cash items/accounts',flush=True)
        # Accountant oracle: cash gross111k is fixed while PPN shifts from Input to Expense.
        tax,version=uuid4(),uuid4()
        def tax_version(account):
            t,v=uuid4(),uuid4()
            a.execute("""SELECT lajur.tambah_versi_pajak(%s,0,%s,'PPN mixed sintetis','beli',%s,'2026-07-01',NULL,'terutang',11,'umum',1,1,%s,'https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021','Fixture sintetis',false)""",(t,'MIX-'+t.hex[:8].upper(),v,account))
            return v
        version=tax_version('1291')
        taxed=cash(100000,mode_pajak='belum_termasuk',versi_pajak=str(version),kredit_ppn='masukan')
        taxed_source,taxed_gl=create([taxed,ap(111000)])
        shifted=cash(111000,mode_pajak='termasuk',versi_pajak=str(version),kredit_ppn='beban')
        event=edit(taxed_source,[shifted,ap(50000)])
        assert sorted(lines(a,event['jurnal']))==sorted([('5600',16100000,0),('1110',0,11100000),('2100',0,5000000)])
        saved=all_rows(admin)
        rejected(lambda:edit(UUID(event['pengganti']),[dict(shifted,mode_pajak='belum_termasuk'),ap(50000)]));assert all_rows(admin)==saved
        print('PASS PPN Masukan→expense with same posted cash111k, AP50k, exact original snapshot reversal; same raw price with changed gross rejected',flush=True)
        # Both GL legs on one bank account must be aggregated in the web preview as in SQL.
        bank_tax=tax_version('1110');bank_cash=cash(100000,mode_pajak='belum_termasuk',versi_pajak=str(bank_tax),kredit_ppn='masukan')
        bank_doc,_=create([bank_cash,ap(111000)])
        from app.dokumen_biaya_koreksi_web import _comparison,_cash_preview
        from app import dokumen_biaya_preview as preview
        values=dict(nomor=domain.info(a,bank_doc)['nomor_akar'],tanggal=DAY.isoformat(),referensi='MIX-NEW-SYNTHETIC',items=[bank_cash,ap(50000)])
        result,labels=preview.hitung(a,values);_cash_preview(result,domain.info(a,bank_doc))
        html=_comparison(a,bank_doc,result,labels,check_cash=True)
        assert 'Rp50.000,00' in html
        bank_event=edit(bank_doc,values['items'])
        assert sorted(lines(a,bank_event['jurnal']))==sorted([('5600',15000000,0),('1110',1100000,0),('1110',0,11100000),('2100',0,5000000)])
        only_ap,_=create([ap(100000,mode_pajak='belum_termasuk',versi_pajak=str(bank_tax),kredit_ppn='masukan')])
        bad_ap=[ap(20000,mode_pajak='belum_termasuk',versi_pajak=str(bank_tax),kredit_ppn='masukan')]
        values=dict(nomor=domain.info(a,only_ap)['nomor_akar'],tanggal=DAY.isoformat(),referensi='MIX-NEW-SYNTHETIC',items=bad_ap)
        result,labels=preview.hitung(a,values)
        try:_comparison(a,only_ap,result,labels,check_cash=True)
        except Exception as exc:
            from app.dokumen_biaya import DokumenTidakValid
            assert isinstance(exc,DokumenTidakValid),exc
        else:raise AssertionError('all-AP bank tax GL change must be rejected by preview too')
        saved=all_rows(admin);rejected(lambda:edit(only_ap,bad_ap));assert all_rows(admin)==saved
        print('PASS web+SQL parity for bank-account debit+credit and all-AP bank tax effects; no silently overwritten debit leg',flush=True)
        # Canonical per-item counterexample stays blocked; no payment allocation is moved or rewritten.
        paid,_=create([ap(111000),ap(111000)])
        payment=a.execute("SELECT lajur.bayar_item_biaya(%s,1::smallint,%s,%s,'1110',3000000)",(paid,uuid4(),DAY)).fetchone()[0]
        saved=all_rows(admin);rejected(lambda:edit(paid,[ap(20000),ap(111000)]));assert all_rows(admin)==saved
        assert a.execute('SELECT urutan,sum(jumlah) FROM lajur.pembayaran_item_biaya WHERE dokumen_id=%s GROUP BY urutan',(paid,)).fetchall()==[(1,3000000)]
        a.execute('SELECT lajur.balik_pembayaran_item_biaya(%s,%s,%s,%s,%s)',(paid,payment,uuid4(),DAY+timedelta(days=1),'Fixture reversal untuk guard'))
        saved=all_rows(admin);rejected(lambda:edit(paid,[ap(20000),ap(111000)]));assert all_rows(admin)==saved
        print('PASS A111k/B111k paid30k on A →A20k denied, including after reversal; original allocation intact',flush=True)
        # Second edit, original-date reports and a payment racing against edit.
        next_event=edit(target,[cash(),ap(21000),ap(10000)])
        assert next_event['versi']==3 and next_event['akar']==str(source)
        assert all(x[3]==0 for x in reports.pengakuan(a,DAY)[1])
        racing,_=create([cash(),ap(111000)]);barrier=Barrier(2)
        def race(which):
            with limited('a') as conn:
                conn.execute("SET statement_timeout='8s'");barrier.wait(timeout=5)
                try:
                    query,args=(CALL,(racing,1,uuid4(),'MIX-NEW-SYNTHETIC',Jsonb([cash(),ap(50000)]),'Koreksi campuran sintetis')) if which==0 else ("SELECT lajur.bayar_item_biaya(%s,2::smallint,%s,%s,'1110',100)",(racing,uuid4(),DAY))
                    return 'ok',conn.execute(query,args).fetchone()[0]
                except psycopg.Error as exc:return 'error',exc.sqlstate
        with ThreadPoolExecutor(max_workers=2) as pool:outcomes=list(pool.map(race,(0,1)))
        assert [x[0] for x in outcomes].count('ok')==1 and [x[1] for x in outcomes if x[0]=='error']==['P0003'],outcomes
        print('PASS second mixed correction/current-leaf/control and edit-vs-payment one-winner race',flush=True)
        # Preserve a clean untouched source for independent browser QA; no payments on it.
        qa,qa_gl=create([cash(),ap(111000)])
        import json,pathlib
        (pathlib.Path(os.environ['LAJUR_EDIT_LAB_BASE'])/'mixed-qa-source.json').write_text(json.dumps(dict(id=str(qa),number=domain.info(a,qa)['nomor_akar'],journal=str(qa_gl),cash_gross=11100000,AP=11100000,date=DAY.isoformat(),purpose='untouched source for independently authorized normal UI test'),indent=2))

if __name__=='__main__':checks()
