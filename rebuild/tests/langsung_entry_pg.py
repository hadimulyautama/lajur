"""Normal staff HTTP create/history/edit entry points against synthetic0017 only."""
from importlib import reload
from unittest.mock import patch
from uuid import UUID
import os
from fastapi.testclient import TestClient
from biaya_terutang_pg import settings,limited,fid
from kontak_pg import base,real,origin
from produk_pg import expect,submit
from koreksi_dokumen_pg import all_rows
from test_dokumen_biaya import item
from test_pajak_stream import Markup
from app import main


def fields(html):
    m=Markup(html)
    return {key:m.find('input',name=key)[-1]['value'] for key in ('csrf','company','request_key','revisi','nomor','tanggal','referensi')}


def business_same(before,admin):
    after=all_rows(admin)
    return all(v==after[k] for k,v in before.items() if k not in ('sesi','percobaan_login'))


def checks():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15440'
    with settings(),real(**base,autocommit=True) as admin,limited('a') as a:
        client=TestClient(reload(main).app,base_url=origin);expect(client.get('/login'),200)
        expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=client.cookies['lajur_login_csrf'])),303)
        new=expect(client.get('/biaya/dokumen/baru',follow_redirects=False),303).headers['location'];data=fields(expect(client.get(new),200).text)
        data.update(tanggal='2026-07-12',referensi='ENTRY0017',aksi='simpan_langsung')
        rows=[item(fid('pemasok-a'),jumlah='111000',akun_kas='1131'),item(fid('pemasok-a'),jumlah='75000',akun_kas='1132')]
        def attach(payload,items):
            for no,row in enumerate(items,1):payload.update({f'item[{no}][{k}]':','.join(v) if k=='tag' else v for k,v in row.items()})
        attach(data,rows);path=expect(submit(client,new.split('?')[0],data),303).headers['location'];ident=UUID(path.rsplit('/',1)[-1])
        listing=expect(client.get('/biaya'),200);assert path in listing.text
        detail=expect(client.get(path),200);assert path+'/ubah' in detail.text
        before=all_rows(admin);form=expect(client.get(path+'/ubah'),200);html=form.text
        assert 'data-immediate-only="1"' in html and 'name="item[1][akun_kas]"' in html
        assert 'Koreksi mengganti catatan biaya dan saldo buku rekening' in html
        values=fields(html);values.update(aksi='periksa',alasan='Perbaikan entry HTTP sintetis')
        replacement=[item(fid('pemasok-a'),jumlah='50000',akun_kas='1132')];attach(values,replacement)
        check=expect(submit(client,path+'/ubah/pratinjau',values),200).json();assert check['can_save'] and 'Dampak kas dan bank' in check['html']
        expect(client.get(path),200);assert business_same(before,admin)
        bad=dict(values,aksi='simpan_koreksi');bad['item[1][mode_bayar]']='terutang';bad['item[1][akun_kas]']=''
        response=expect(submit(client,path+'/ubah',bad),422);assert 'tetap langsung' in response.text and '50000' in response.text
        assert business_same(before,admin)
        values['aksi']='simpan_koreksi';result=expect(submit(client,path+'/ubah',values),303);target=result.headers['location'];assert target!=path
        after=all_rows(admin);assert expect(submit(client,path+'/ubah',values),303).headers['location']==target;assert all_rows(admin)==after
        wrong=dict(values);wrong['item[1][jumlah]']='50001';expect(submit(client,path+'/ubah',wrong),409);assert business_same(after,admin)
        assert 'versi 2' in expect(client.get('/biaya'),200).text.lower()
        with patch.dict(os.environ,{'LAJUR_KOREKSI_DOKUMEN_ENABLED':'0'}):
            expect(client.get('/health'),200);expect(client.get(target),200);expect(client.get(target+'/ubah'),404)
        print('PASS normal HTTP directSave→Biaya list/detail→Ubah allcash: editablebank/inlineimpact/read-only preview+Cancel, badmode422 retainedinput/zero writes, native303/replay/conflict, currentlogicalversion and flagoff safe readers',flush=True)

if __name__=='__main__':checks()
