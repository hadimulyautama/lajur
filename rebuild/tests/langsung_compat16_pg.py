"""New reader before0017: scoped reads stay compatible with synthetic0016."""
from importlib import reload
import os
from fastapi.testclient import TestClient
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real,origin
from produk_pg import expect,submit
from koreksi_dokumen_pg import all_rows
from app import main,dokumen_biaya_langsung_gate as direct,dokumen_biaya_koreksi as domain


def checks():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15440'
    with settings(),real(**base,autocommit=True) as admin,limited('a') as a:
        assert not direct.installed(a)
        ident=a.execute("SELECT d.id FROM lajur.draf_dokumen_biaya d JOIN lajur.posting_dokumen_biaya p ON p.id=d.id WHERE EXISTS(SELECT FROM lajur.item_biaya_terbaca i WHERE i.dokumen_id=d.id) AND NOT EXISTS(SELECT FROM lajur.item_biaya_terbaca i WHERE i.dokumen_id=d.id AND i.mode_bayar<>'langsung') AND NOT EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya k WHERE k.asal_id=d.id) LIMIT 1").fetchone()[0]
        meta=domain.info(a,ident);assert not meta['boleh_ubah'] and not meta['langsung_siap']
        before=all_rows(admin);client=TestClient(reload(main).app,base_url=origin)
        expect(client.get('/health'),200);expect(client.get('/login'),200)
        expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=client.cookies['lajur_login_csrf'])),303)
        expect(client.get('/biaya'),200);detail=expect(client.get('/biaya/dokumen/'+str(ident)),200)
        assert 'Ubah belum mendukung biaya yang seluruhnya dibayar langsung.' in detail.text
        after=all_rows(admin);assert all(v==after[k] for k,v in before.items() if k not in ('sesi','percobaan_login'))
        print('PASS new reader on0016: health/list/cashdetail, no registry SELECT grant, allcash explicitly blocked before0017; business hashes unchanged',flush=True)

if __name__=='__main__':checks()
