"""Read-only duplicate-template contract against the existing synthetic expense fixture."""
from datetime import timedelta
from importlib import reload
import os
from unittest.mock import patch
from uuid import UUID
from fastapi.testclient import TestClient
from biaya_terutang_pg import limited,settings
from kontak_pg import base,real,origin
from produk_pg import expect,submit
from test_pajak_stream import Markup
import app.main as main
from app.biaya_terutang import hari_ini

TABLES=('draf_dokumen_biaya','audit_draf_dokumen_biaya','nomor_dokumen_biaya',
        'posting_dokumen_biaya','item_dokumen_biaya','draf','jurnal','baris_jurnal','audit_posting')
def digest(admin):
    return [admin.execute("SELECT md5(coalesce(string_agg(v::text,'' ORDER BY v::text),'')) FROM (SELECT to_jsonb(t) v FROM lajur."+table+" t) q").fetchone()[0] for table in TABLES]

def checks():
    with settings(),patch.dict(os.environ,{'LAJUR_DOKUMEN_BIAYA_ENABLED':'1','LAJUR_KOREKSI_ITEM_ENABLED':'1',
            'LAJUR_FAKTUR_JASA_ENABLED':'1','LAJUR_PPN_FAKTUR_JASA_ENABLED':'1'}),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
        assert admin.execute("SELECT current_setting('server_version_num')").fetchone()==('180007',)
        source=a.execute("""SELECT d.id,d.nomor,d.item FROM lajur.draf_dokumen_biaya d
            JOIN lajur.posting_dokumen_biaya p ON (p.perusahaan_id,p.id)=(d.perusahaan_id,d.id)
            WHERE d.referensi='DIRECT-SYNTHETIC' ORDER BY d.id LIMIT 1""").fetchone()
        assert source is not None,'Run the focused direct-save synthetic fixture first'
        source_id,number,items=source;app=reload(main).app;client=TestClient(app,base_url=origin)
        expect(client.get('/login'),200)
        expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=client.cookies['lajur_login_csrf'])),303)
        before=digest(admin)
        detail=expect(client.get(f'/biaya/dokumen/{source_id}'),200).text
        assert Markup(detail).find('a',href=f'/biaya/dokumen/{source_id}/duplikat')
        response=expect(client.get(f'/biaya/dokumen/{source_id}/duplikat'),200)
        mark=Markup(response.text);target=mark.find('form',method='post')[-1]['action']
        target_id=UUID(target.rsplit('/',1)[-1]);assert target_id!=source_id
        def value(name):return mark.find('input',name=name)[-1]['value']
        assert (value('nomor'),value('tanggal'),value('referensi'),value('revisi'))==('',hari_ini().isoformat(),'','0')
        assert value('salinan_dari')==str(source_id)
        assert 'Pembayaran, status pelunasan, dan jurnal asal tidak disalin' in response.text
        assert all(value(f'item[{i}][jumlah]')==item['jumlah'] for i,item in enumerate(items,1))
        assert all(value(f'item[{i}][jatuh_tempo]')=='' for i in range(1,len(items)+1))
        assert a.execute('SELECT id FROM lajur.draf_dokumen_biaya WHERE id=%s',(target_id,)).fetchone() is None
        assert digest(admin)==before
        # A second GET is a second unsaved form, not the first form's business identity.
        second=Markup(expect(client.get(f'/biaya/dokumen/{source_id}/duplikat'),200).text)
        assert second.find('form',method='post')[-1]['action']!=target
        fields={name:value(name) for name in ('csrf','company','request_key','revisi','salinan_dari')}
        fields.update(nomor='',tanggal=hari_ini().isoformat(),referensi='SYN-NEW-PROOF',aksi='periksa')
        for i,item in enumerate(items,1):
            copied=dict(item,akun_kas='1110' if item['mode_bayar']=='langsung' else '',
                        jatuh_tempo=(hari_ini()+timedelta(days=7)).isoformat() if item['mode_bayar']=='terutang' else '')
            fields.update({f'item[{i}][{k}]':','.join(v) if k=='tag' else v for k,v in copied.items()})
        preview=expect(submit(client,target+'/pratinjau',fields),200).json()
        assert preview['state']=='valid' and 'Rp422.000,00' in preview['html']
        rendered=expect(submit(client,target,dict(fields,aksi='tambah')),200).text
        assert str(source_id) in rendered and 'Salinan biaya · belum disimpan' in rendered
        expect(client.get('/biaya'),200)
        assert digest(admin)==before
        assert b.execute('SELECT id FROM lajur.draf_dokumen_biaya WHERE id=%s',(source_id,)).fetchone() is None
        print('PASS detail action, fresh duplicate identities/raw amounts/today/reset billing fields, preview422k and Add/source banner retention; zero business writes',flush=True)
        print('PASS original source unchanged, no source payment/journal status carried, tenant B cannot read source; no hosted access',flush=True)

if __name__=='__main__':checks()
