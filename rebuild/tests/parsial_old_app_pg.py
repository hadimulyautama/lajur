"""Run ONLY with frozen application4df on new0016 schema: old reader fails, old POST preserves invariants."""
from importlib import reload
from unittest.mock import patch
from uuid import UUID,uuid4
from datetime import date
import os
from fastapi.testclient import TestClient
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real,origin
from produk_pg import expect,submit
from koreksi_dokumen_pg import ap
from test_pajak_stream import Markup
from app import main


def checks():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15439'
    assert 'lajur-koreksi-biaya/rebuild/app/main.py' in main.__file__
    flags=dict(LAJUR_DOKUMEN_BIAYA_ENABLED='1',LAJUR_KOREKSI_ITEM_ENABLED='1',LAJUR_KOREKSI_DOKUMEN_ENABLED='0')
    with settings(),patch.dict(os.environ,flags),real(**base,autocommit=True) as admin,limited('a') as a:
        client=TestClient(reload(main).app,base_url=origin);expect(client.get('/health'),503)
        expect(client.get('/login'),200);expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=client.cookies['lajur_login_csrf'])),303)
        for table in ('item_dokumen_biaya','pembayaran_item_biaya'):
            try:a.execute('SELECT * FROM lajur.'+table+' LIMIT 1')
            except Exception as exc:assert exc.sqlstate=='42501'
            else:raise AssertionError('Old raw reader unexpectedly allowed')
        new=expect(client.get('/biaya/dokumen/baru',follow_redirects=False),303).headers['location'];html=expect(client.get(new),200).text
        m=Markup(html);data={k:m.find('input',name=k)[-1]['value'] for k in ('csrf','company','request_key','revisi','nomor')}
        data.update(tanggal='2026-07-12',referensi='OLD-POST-SYNTHETIC',aksi='simpan_langsung')
        for no,row in enumerate([ap(111000),ap(111000)],1):data.update({f'item[{no}][{k}]':','.join(v) if k=='tag' else v for k,v in row.items()})
        target_path=expect(submit(client,new.split('?')[0],data),303).headers['location'];target=UUID(target_path.rsplit('/',1)[-1])
        assert a.execute('SELECT count(*) FROM lajur.jangkar_item_biaya WHERE dokumen_id=%s',(target,)).fetchone()==(2,)
        pay=dict(csrf=data['csrf'],company=data['company'],request_key=str(uuid4()),tanggal='2026-07-13',rekening='1110',jumlah='30000')
        expect(submit(client,target_path+'/item/1/bayar',pay),303)
        assert a.execute("SELECT count(*) FROM lajur.konteks_pembayaran_biaya WHERE dokumen_id=%s AND jenis='bayar'",(target,)).fetchone()==(1,)
        assert a.execute('SELECT lajur.cek_konteks_bayar_biaya()').fetchone()==(True,)
        print('PASS frozen4df old health503/rawSELECT42501 on0016; old native directSave+pay POST still creates complete SELF mappings/context, no silent legacy allocation',flush=True)

if __name__=='__main__':checks()
