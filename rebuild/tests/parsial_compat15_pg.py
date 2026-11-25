"""New reader boots before0016; read-only business probe on preserved schema0015."""
from importlib import reload
from unittest.mock import patch
import os
from fastapi.testclient import TestClient
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real,origin
from produk_pg import expect,submit
from koreksi_dokumen_pg import all_rows,DAY
from parsial_koreksi_pg import FLAGS
from app import main,dokumen_biaya_parsial_gate as gate,dokumen_biaya_koreksi as domain,dokumen_biaya_laporan as reports


def checks():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15438'
    with settings(),patch.dict(os.environ,FLAGS),real(**base,autocommit=True) as admin,limited('a') as a:
        assert not gate.installed(a)
        client=TestClient(reload(main).app,base_url=origin);expect(client.get('/health'),200);expect(client.get('/login'),200)
        expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=client.cookies['lajur_login_csrf'])),303)
        doc=a.execute('''SELECT p.id FROM lajur.posting_dokumen_biaya p WHERE NOT EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya k WHERE k.asal_id=p.id)
         AND EXISTS(SELECT FROM lajur.item_dokumen_biaya i WHERE i.dokumen_id=p.id AND i.mode_bayar='langsung')
         AND EXISTS(SELECT FROM lajur.item_dokumen_biaya i WHERE i.dokumen_id=p.id AND i.mode_bayar='terutang')
         AND NOT EXISTS(SELECT FROM lajur.pembayaran_item_biaya x WHERE x.dokumen_id=p.id) LIMIT 1''').fetchone()[0]
        before=all_rows(admin);path='/biaya/dokumen/'+str(doc)
        expect(client.get('/biaya'),200);expect(client.get(path),200);assert 'Simpan perubahan' in expect(client.get(path+'/ubah'),200).text
        assert domain.info(a,doc)['boleh_ubah'];assert all(x[-1]==0 for x in reports.pengakuan(a,DAY)[1]);assert all_rows(admin)==before
        print('PASS new0016 code before migration on preserved0015: health/list/mixed detail/Edit/controls/read-only; no business changes or0016 schema',flush=True)

if __name__=='__main__':checks()
