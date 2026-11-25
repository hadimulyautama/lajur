"""Targeted changed-authority fixtures: reject atomically, replay committed intent safely."""
from importlib import reload
import os
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
from biaya_terutang_pg import fid,limited,settings
from kontak_pg import base,real,origin
from produk_pg import expect,submit
from test_dokumen_biaya import item
from test_pajak_stream import Markup
import app.main as main

TABLES=('draf_dokumen_biaya','audit_draf_dokumen_biaya','nomor_dokumen_biaya',
        'posting_dokumen_biaya','item_dokumen_biaya','draf','jurnal','baris_jurnal','audit_posting')
def digest(admin):
    return [admin.execute("SELECT md5(coalesce(string_agg(v::text,'' ORDER BY v::text),'')) FROM (SELECT to_jsonb(t) v FROM lajur."+table+" t) q").fetchone()[0] for table in TABLES]

def main_check():
    with settings(),patch.dict(os.environ,{'LAJUR_DOKUMEN_BIAYA_ENABLED':'1','LAJUR_KOREKSI_ITEM_ENABLED':'1',
            'LAJUR_FAKTUR_JASA_ENABLED':'1','LAJUR_PPN_FAKTUR_JASA_ENABLED':'1'}),real(**base,autocommit=True) as admin,limited('a') as a:
        assert admin.execute("SELECT current_setting('server_version_num')").fetchone()==('180007',)
        app=reload(main).app;client=TestClient(app,base_url=origin)
        expect(client.get('/login'),200)
        expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=client.cookies['lajur_login_csrf'])),303)
        company=a.execute('SELECT perusahaan_id FROM lajur.konteks()').fetchone()[0]
        # Reuse an already installed synthetic catalogue. No duplicate catalogue seed.
        tax,version=admin.execute("""SELECT p.id,v.id FROM lajur.pajak p JOIN lajur.versi_pajak v
            ON (p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)
            WHERE p.perusahaan_id=%s AND p.kode LIKE 'SYN-DIRECT-%%' AND p.aktif
              AND v.mulai='2026-07-01' AND v.tarif=11 ORDER BY p.id LIMIT 1""",(company,)).fetchone()
        rows=[item(fid('pemasok-a'),jumlah='100',mode_pajak='belum_termasuk',versi_pajak=str(version),kredit_ppn='masukan')]
        def prepare():
            html=expect(client.get('/biaya/dokumen/baru'),200).text
            mark=Markup(html)
            path=mark.find('form',method='post')[-1]['action']
            data={name:mark.find('input',name=name,type='hidden')[-1]['value'] for name in ('csrf','company','request_key','revisi')}
            data.update(nomor='',tanggal='2026-07-12',referensi='SYN-CHANGE-AFTER-PREVIEW',aksi='simpan_langsung')
            for i,row in enumerate(rows,1):
                data.update({f'item[{i}][{k}]':','.join(v) if k=='tag' else v for k,v in row.items()})
            expect(submit(client,path+'/pratinjau',dict(data,aksi='periksa')),200)
            return path,data
        period=admin.execute('SELECT id FROM lajur.periode WHERE perusahaan_id=%s AND %s::date BETWEEN awal AND akhir AND terbuka',(company,'2026-07-12')).fetchone()[0]
        scenarios=[('period closed',"UPDATE lajur.periode SET terbuka=%s WHERE id=%s",(period,),409),
                   ('cash account archived',"UPDATE lajur.rekening SET aktif=%s WHERE perusahaan_id=%s AND kode='1110'",(company,),422),
                   ('tax master archived',"UPDATE lajur.pajak SET aktif=%s WHERE perusahaan_id=%s AND id=%s",(company,tax),422)]
        for label,sql,params,status in scenarios:
            path,data=prepare();before=digest(admin)
            admin.execute(sql,(False,*params))
            try:
                response=expect(submit(client,path,data),status)
                assert digest(admin)==before,label
                html=Markup(response.text)
                assert html.find('input',name='request_key',type='hidden')[-1]['value']==data['request_key']
                assert html.find('input',name='revisi',type='hidden')[-1]['value']=='0'
                assert 'Isian tetap tersedia' in response.text
            finally:
                admin.execute(sql,(True,*params))
            print('PASS valid preview -> '+label+' -> atomic rejection; draft/number/audit/GL hash unchanged; input/key retained',flush=True)
        # A committed retry must not become a new validation attempt after masters change.
        path,data=prepare();expect(submit(client,path,data),303);after=digest(admin)
        admin.execute(scenarios[1][1],(False,company));admin.execute(scenarios[2][1],(False,company,tax))
        try:
            expect(submit(client,path,data),303)
            assert digest(admin)==after
        finally:
            admin.execute(scenarios[1][1],(True,company));admin.execute(scenarios[2][1],(True,company,tax))
        print('PASS committed replay after cash/tax archive returns303 without another journal; fixture masters restored',flush=True)

if __name__=='__main__':main_check()
