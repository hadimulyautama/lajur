"""Additional independent accounting oracles and authorization races for0016."""
from contextlib import contextmanager
from datetime import timedelta
from importlib import reload
from unittest.mock import patch
from uuid import UUID,uuid4
import os
from fastapi import HTTPException
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real,origin
from produk_pg import expect,submit
from koreksi_dokumen_pg import ap,all_rows,lines,rejected,DAY,CALL
from parsial_koreksi_pg import FLAGS,PAY,REV
from app import main,web,dokumen_biaya_preview as preview,dokumen_biaya_koreksi_web as edit_web,dokumen_biaya_koreksi as domain,dokumen_biaya_laporan as reports


def checks():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15439'
    with settings(),patch.dict(os.environ,FLAGS),real(**base,autocommit=True) as admin,limited('a') as a:
        def create(rows):
            doc=uuid4();a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'PARTIAL-EDGES',%s)",(doc,uuid4(),DAY,Jsonb(rows)))
            journal=a.execute('SELECT lajur.posting_multibaris_biaya(%s,1,%s)',(doc,uuid4())).fetchone()[0];return doc,journal
        def edit(doc,rows):return a.execute(CALL,(doc,1,uuid4(),'PARTIAL-EDGES',Jsonb(rows),'Perbaikan partial berpajak')).fetchone()[0]
        t,v=uuid4(),uuid4();a.execute("SELECT lajur.tambah_versi_pajak(%s,0,%s,'PPN partial sintetis','beli',%s,'2026-07-01',NULL,'terutang',11,'umum',1,1,'1291','https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021','Fixture sintetis',false)",(t,'PART-'+t.hex[:8].upper(),v))
        def taxed(amount,mode):return ap(amount,mode_pajak=mode,versi_pajak=str(v),kredit_ppn='masukan')
        source,journal=create([taxed(100000,'belum_termasuk'),ap(111000)])
        payment=a.execute(PAY,(source,1,uuid4(),DAY+timedelta(days=1),3000000)).fetchone()[0]
        before=all_rows(admin);rejected(lambda:edit(source,[taxed(20000,'belum_termasuk'),ap(111000)]));assert all_rows(admin)==before
        rows=[taxed(50000,'termasuk'),ap(111000)]
        meta=domain.info(a,source);values=dict(nomor=meta['nomor_akar'],tanggal=DAY.isoformat(),referensi='PARTIAL-EDGES',items=rows)
        result,labels=preview.hitung(a,values);edit_web._cash_preview(result,meta)
        assert result.total==16100000 and result.items[0].ppn==495495 and result.items[0].nilai_sebelum_pajak==4504505
        event=edit(source,rows);target=UUID(event['pengganti'])
        assert sorted(lines(a,event['jurnal']))==sorted([('5600',15604505,0),('1291',495495,0),('2100',0,16100000)])
        assert sum(x[-1] for x in reports.pengakuan(a,DAY+timedelta(days=1))[0] if x[2]==target)==13100000
        assert all(x[-1]==0 for x in reports.pengakuan(a,DAY+timedelta(days=1))[1])
        print('PASS partial PPN11%: A20excl gross22.2 belowpaid30 rejected; A50incl net45045.05/tax4954.95+B111 GL161/AP131 matches preview and cutoff control0',flush=True)
        future,_=create([ap(111000),ap(111000)])
        p=a.execute(PAY,(future,1,uuid4(),DAY+timedelta(days=10),10000000)).fetchone()[0]
        a.execute(REV,(future,p,uuid4(),DAY+timedelta(days=20),'Balik untuk timeline mundur'))
        a.execute(PAY,(future,1,uuid4(),DAY+timedelta(days=30),2000000))
        before=all_rows(admin);rejected(lambda:a.execute(PAY,(future,1,uuid4(),DAY+timedelta(days=15),5000000)));assert all_rows(admin)==before
        a.execute(PAY,(future,1,uuid4(),DAY+timedelta(days=25),5000000))
        assert a.execute('SELECT minimum_bruto,dibayar FROM lajur.item_biaya_terbaca WHERE dokumen_id=%s AND urutan=1',(future,)).fetchone()==(10000000,7000000)
        print('PASS backdated candidate50 day15 rejected with no writes; day25 accepted, peak100/net70 includes future events',flush=True)
        # Inject a final receipt failure: new target mapping, reverse and replacement must all roll back.
        original_gl=lines(a,journal)
        admin.execute("CREATE FUNCTION lajur.qa_fail_partial_reservation() RETURNS trigger LANGUAGE plpgsql AS $$BEGIN RAISE EXCEPTION 'Synthetic final phase failure'; END$$")
        admin.execute('CREATE TRIGGER qa_fail_partial_reservation BEFORE INSERT ON lajur.reservasi_koreksi_dokumen_biaya FOR EACH STATEMENT EXECUTE FUNCTION lajur.qa_fail_partial_reservation()')
        try:
            before=all_rows(admin);rejected(lambda:edit(target,[taxed(60000,'termasuk'),ap(111000)]));assert all_rows(admin)==before and lines(a,journal)==original_gl
        finally:
            admin.execute('DROP TRIGGER qa_fail_partial_reservation ON lajur.reservasi_koreksi_dokumen_biaya');admin.execute('DROP FUNCTION lajur.qa_fail_partial_reservation()')
        print('PASS final-phase failure rolls back replacement, reversal, mapping, lineage, numbering and audit; original GL/payment untouched',flush=True)
        # Payment GET must re-authorize after closing its data snapshot, before private HTML is returned.
        client=TestClient(reload(main).app,base_url=origin);expect(client.get('/login'),200)
        expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=client.cookies['lajur_login_csrf'])),303)
        actor=a.execute('SELECT pengguna_id FROM lajur.konteks()').fetchone()[0]
        original_principal=web._principal
        for path in ('/biaya/dokumen/'+str(target)+'/item/1/bayar','/biaya/dokumen/'+str(target)+'/pembayaran/'+str(payment)+'/koreksi'):
            @contextmanager
            def revoke_after_snapshot(session,**kw):
                with original_principal(session,**kw) as conn:yield conn
                if kw.get('read_snapshot'):admin.execute('UPDATE lajur.pengguna SET aktif=false WHERE id=%s',(actor,))
            try:
                with patch.object(web,'_principal',revoke_after_snapshot):
                    response=client.get(path);assert response.status_code in (401,403),response.status_code
            finally:admin.execute('UPDATE lajur.pengguna SET aktif=true WHERE id=%s',(actor,))
        print('PASS payment and reversal GET deny private HTML after user revoked during snapshot; auth state restored in finally',flush=True)

if __name__=='__main__':checks()
