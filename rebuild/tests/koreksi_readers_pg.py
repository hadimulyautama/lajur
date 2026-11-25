"""Read-only lineage/AP reconciliation checks, independent of the write feature flag."""
from datetime import date,timedelta
import os
from unittest.mock import patch
import psycopg
from uuid import uuid4
from biaya_terutang_pg import limited,settings
from kontak_pg import base,real
from app import db,dokumen_biaya_koreksi as domain,dokumen_biaya_koreksi_gate as gate,dokumen_biaya_laporan as reports

DAY=date(2026,7,12)
def checks():
    with settings(),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
        root,leaf=admin.execute("SELECT akar_id,pengganti_id FROM lajur.koreksi_dokumen_biaya WHERE versi=3 ORDER BY id LIMIT 1").fetchone()
        assert root and leaf,'Run SQL-core correction fixture before read model checks'
        assert gate.installed(a) and gate.ready(a)
        with db.identitas() as identity:assert gate.installed(identity) and gate.ready(identity)
        assert a.execute('SELECT lajur.periode_dokumen_biaya_terbuka(%s)',(root,)).fetchone()==(True,)
        assert b.execute('SELECT lajur.periode_dokumen_biaya_terbuka(%s)',(root,)).fetchone()==(None,)
        assert a.execute('SELECT lajur.periode_dokumen_biaya_terbuka(%s)',(uuid4(),)).fetchone()==(None,)
        try:a.execute('SELECT * FROM lajur.periode LIMIT 1')
        except psycopg.errors.InsufficientPrivilege:pass
        else:raise AssertionError('No broad SELECT periode grant may be added')
        old=domain.info(a,root);current=domain.info(a,leaf)
        assert old['pengganti'] and old['terbaru']==leaf and not old['boleh_ubah']
        assert current['akar']==root and current['versi']==3 and current['boleh_ubah']
        assert b.execute('SELECT id FROM lajur.koreksi_dokumen_biaya WHERE akar_id=%s',(root,)).fetchone() is None
        assert domain.info(b,root) is None
        assert len(domain.history(a,root))==2
        numbered=a.execute(domain.LIST_CURRENT,(old['nomor_akar'],old['nomor_akar'],old['nomor_akar'],0)).fetchall()
        assert len(numbered)==1 and numbered[0][0]==leaf and numbered[0][1]==old['nomor_akar']+' · versi 3',numbered
        print('PASS metadata/root/leaf/history/list identity and tenant isolation; identity readiness without data grant',flush=True)
        snapshots=[]
        for flag in ('1','0'):
            with patch.dict(os.environ,{'LAJUR_KOREKSI_DOKUMEN_ENABLED':flag}):
                with real(**dict(base,user='lajur_pilot_a',password='synthetic-only-role-a-222')) as read:
                    read.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
                    earlier,control_before=reports.pengakuan(read,DAY-timedelta(days=1))
                    current_rows,control=reports.pengakuan(read,DAY)
                own=[x for x in current_rows if x[2]==leaf]
                assert sum(x[10] for x in own)==13200000,own
                assert not any(x[2] in (root,leaf) for x in earlier)
                previous=admin.execute('SELECT asal_id FROM lajur.koreksi_dokumen_biaya WHERE akar_id=%s',(root,)).fetchall()
                assert not any(x[2] in {doc for (doc,) in previous} for x in current_rows)
                assert all(row[3]==0 for row in control),control
                assert all(x[3]==old['nomor_akar'] for x in own)
                snapshots.append((earlier,control_before,current_rows,control))
        assert snapshots[0]==snapshots[1]
        print('PASS original-date restatement132k, no superseded AP double count, source+reverse+replacement GL reconciles, write-flag-off reads unchanged',flush=True)

if __name__=='__main__':checks()
