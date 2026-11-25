"""Targeted read-only integration of correction history into duplicate forms."""
from datetime import timedelta
from importlib import reload
import os
import re
from unittest.mock import patch
from uuid import UUID
from fastapi.testclient import TestClient
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real,origin
from produk_pg import expect,submit
from test_pajak_stream import Markup
from koreksi_dokumen_pg import all_rows
from app import main,dokumen_biaya_koreksi as domain,dokumen_biaya_duplikat as duplicate
from app.biaya_terutang import hari_ini


def checks():
    with settings(),patch.dict(os.environ,{'LAJUR_DOKUMEN_BIAYA_ENABLED':'1','LAJUR_KOREKSI_ITEM_ENABLED':'1',
             'LAJUR_FAKTUR_JASA_ENABLED':'1','LAJUR_PPN_FAKTUR_JASA_ENABLED':'1','LAJUR_KOREKSI_DOKUMEN_ENABLED':'1'}),real(**base,autocommit=True) as admin,limited('a') as a:
        record=a.execute('''SELECT k.pengganti_id,k.akar_id FROM lajur.koreksi_dokumen_biaya k
          WHERE k.versi=2 AND EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya n WHERE n.akar_id=k.akar_id AND n.versi=3) ORDER BY k.id LIMIT 1''').fetchone()
        assert record,'Use existing correction fixture; do not silently seed financial data'
        source,root=record;meta=domain.info(a,source);latest=domain.info(a,meta['terbaru'])
        assert meta['versi']==2 and meta['pengganti'] and latest['versi']>=3
        stored=a.execute('SELECT nomor,tanggal,referensi,item,revisi FROM lajur.draf_dokumen_biaya WHERE id=%s',(source,)).fetchone()
        client=TestClient(reload(main).app,base_url=origin)
        expect(client.get('/login'),200);expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=client.cookies['lajur_login_csrf'])),303)
        def snapshot():
            rows=all_rows(admin);rows['_last_values']=admin.execute("SELECT jsonb_agg(jsonb_build_array(sequencename,last_value) ORDER BY sequencename) FROM pg_sequences WHERE schemaname='lajur'").fetchone()[0];return rows
        before=snapshot();path='/biaya/dokumen/'+str(source)
        historical=expect(client.get(path),200).text
        assert 'Duplikat versi ini' in historical and path+'/ubah' not in historical
        current=expect(client.get('/biaya/dokumen/'+str(latest['id'])),200).text
        assert 'Duplikat biaya' in current and '/'+str(latest['id'])+'/ubah' in current
        copy=expect(client.get(path+'/duplikat'),200).text;mark=Markup(copy)
        target=mark.find('form',method='post')[-1]['action'];assert UUID(target.rsplit('/',1)[-1])!=source
        def value(name):return mark.find('input',name=name)[-1]['value']
        assert meta['nomor_akar']+'</a>' in copy and 'versi dokumen 2' in copy
        assert 'salinan tetap memakai versi ini' in copy and '/'+str(latest['id'])+'">Buka versi terbaru' in copy
        assert (value('nomor'),value('revisi'),value('referensi'))==('','0','')
        assert value('salinan_dari')==str(source) and value('tanggal')==hari_ini().isoformat()
        assert [value(f'item[{i}][jumlah]') for i in range(1,len(stored[3])+1)]==[x['jumlah'] for x in stored[3]]
        assert all(value(f'item[{i}][jatuh_tempo]')=='' for i in range(1,len(stored[3])+1))
        fields={key:value(key) for key in ('csrf','company','request_key','revisi','salinan_dari')}
        fields.update(nomor='',tanggal=hari_ini().isoformat(),referensi='BUKTI-BARU-DUPLIKAT',q='QA',aksi='cari')
        for i,row in enumerate(stored[3],1):
            fresh=dict(row,akun_kas='1110' if row['mode_bayar']=='langsung' else '',jatuh_tempo=(hari_ini()+timedelta(days=7)).isoformat() if row['mode_bayar']=='terutang' else '')
            fields.update({f'item[{i}][{key}]':','.join(v) if key=='tag' else v for key,v in fresh.items()})
        for action in ('cari','tambah','periksa'):
            response=submit(client,target,dict(fields,aksi=action))
            assert response.status_code==200,(action,response.status_code,re.findall(r'<p role="alert"[^>]*>(.*?)</p>',response.text),[x.get('mode_pajak') for x in stored[3]],fields['referensi'])
            assert 'versi dokumen 2' in response.text and meta['nomor_akar']+'</a>' in response.text
            assert Markup(response.text).find('input',name='salinan_dari')[-1]['value']==str(source)
        bad=dict(fields,aksi='periksa',**{'item[1][akun_beban]':'99999'})
        response=expect(submit(client,target,bad),422)
        assert 'versi dokumen 2' in response.text and '99999' in response.text
        expect(client.get('/biaya'),200);assert snapshot()==before
        # Latest version must not be called draft revision1; draft uses revision terminology.
        copy_latest=expect(client.get('/biaya/dokumen/'+str(latest['id'])+'/duplikat'),200).text
        assert 'versi dokumen '+str(latest['versi']) in copy_latest
        draft=a.execute('SELECT d.id,d.revisi FROM lajur.draf_dokumen_biaya d WHERE NOT EXISTS(SELECT FROM lajur.posting_dokumen_biaya p WHERE p.id=d.id) LIMIT 1').fetchone()
        assert draft
        draft_html=expect(client.get('/biaya/dokumen/'+str(draft[0])+'/duplikat'),200).text
        assert 'draf · revisi tersimpan '+str(draft[1]) in draft_html
        assert snapshot()==before
        print('PASS historical and current source logical number/document version; historical copy stays selected physical version, fresh identity and original amounts',flush=True)
        print('PASS source identity retained through Search/Add/Review/422; draft revision correctly distinguished; all business rows and sequence last_values unchanged',flush=True)

if __name__=='__main__':checks()
