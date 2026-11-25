"""Normal HTTP composition: direct Save → history → mixed Edit with one explicit correction."""
from datetime import date
from importlib import reload
import os
from unittest.mock import patch
from uuid import UUID
from fastapi.testclient import TestClient
from biaya_terutang_pg import settings,limited,fid
from kontak_pg import base,real,origin
from produk_pg import expect,submit
from test_dokumen_biaya import item
from test_pajak_stream import Markup
from koreksi_dokumen_pg import DAY,ap,all_rows,lines
from app import main,dokumen_biaya_koreksi as domain,dokumen_biaya_campuran_gate as mixed,dokumen_biaya_koreksi_gate as gate


def fields(html,rows,*,action,day=DAY):
    mark=Markup(html)
    data={k:mark.find('input',name=k)[-1]['value'] for k in ('csrf','company','request_key','revisi','nomor')}
    data.update(tanggal=day.isoformat(),referensi='MIX-HTTP-NEW',aksi=action)
    for no,row in enumerate(rows,1):data.update({f'item[{no}][{key}]':','.join(v) if key=='tag' else v for key,v in row.items()})
    return data


def checks():
    flags=dict(LAJUR_DOKUMEN_BIAYA_ENABLED='1',LAJUR_KOREKSI_ITEM_ENABLED='1',LAJUR_FAKTUR_JASA_ENABLED='1',LAJUR_PPN_FAKTUR_JASA_ENABLED='1',LAJUR_KOREKSI_DOKUMEN_ENABLED='1')
    with settings(),patch.dict(os.environ,flags),real(**base,autocommit=True) as admin,limited('a') as a:
        client=TestClient(reload(main).app,base_url=origin)
        expect(client.get('/health'),200);expect(client.get('/login'),200)
        expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=client.cookies['lajur_login_csrf'])),303)
        new=expect(client.get('/biaya/dokumen/baru',follow_redirects=False),303).headers['location']
        rows=[item(fid('pemasok-a'),jumlah='111000'),ap(111000)]
        payload=fields(expect(client.get(new),200).text,rows,action='simpan_langsung')
        path=expect(submit(client,new.split('?')[0],payload),303).headers['location'];source=UUID(path.rsplit('/',1)[-1])
        number=domain.info(a,source)['nomor_akar'];original=all_rows(admin)
        assert path+'/ubah' in expect(client.get('/biaya',params={'q':number}),200).text or path in expect(client.get('/biaya',params={'q':number}),200).text
        assert path+'/ubah' in expect(client.get(path),200).text
        html=expect(client.get(path+'/ubah'),200).text;markup=Markup(html)
        assert 'Rekening tetap: 1110' in html and 'Item kas asal dipertahankan' in html
        for name,value in [('mode_bayar','langsung'),('akun_kas','1110'),('penerima',str(fid('pemasok-a')))]:
            inputs=markup.find('input',name='item[1]['+name+']')
            assert inputs[-1]['value']==value
        assert 'value="hapus:1"' not in html and 'value="salin:2"' not in html
        target_rows=[rows[0],ap(20000),ap(10000)]
        edit=fields(html,target_rows,action='simpan_koreksi');edit['alasan']='Perbaikan biaya campuran HTTP'
        preview=expect(submit(client,path+'/ubah/pratinjau',dict(edit,aksi='periksa')),200).json()
        assert preview['can_save'] and all(v in preview['html'] for v in ('Rp222.000,00','Rp141.000,00','Rp111.000,00','Rp30.000,00'))
        assert all_rows(admin)==original
        rejected=expect(submit(client,path+'/ubah',dict(edit,aksi='hapus:1')),422)
        assert 'Item asal biaya campuran dipertahankan' in rejected.text and all_rows(admin)==original
        bad=dict(edit,**{'item[1][jumlah]':'110000'})
        response=expect(submit(client,path+'/ubah/pratinjau',dict(bad,aksi='periksa')),422)
        assert 'bruto kas harus tetap' in response.json()['message'];assert all_rows(admin)==original
        bad_result=expect(submit(client,path+'/ubah',bad),422)
        assert '110000' in bad_result.text and all_rows(admin)==original
        added=expect(submit(client,path+'/ubah',dict(fields(html,rows,action='tambah'),alasan='Tambah item AP')),200).text
        assert Markup(added).find('input',name='item[1][mode_bayar]')[-1]['value']=='langsung'
        assert Markup(added).find('input',name='item[3][mode_bayar]')[-1]['value']=='terutang'
        assert 'value="hapus:3"' in added and all_rows(admin)==original
        print('PASS direct Save→list/detail→mixed Edit, locked cash controls, inline cost/AP/cash comparison, forbidden action/gross retained without mutation, appendAP preserves cash',flush=True)
        response=expect(submit(client,path+'/ubah',edit),303);target=UUID(response.headers['location'].rsplit('/',1)[-1])
        event=a.execute('SELECT jurnal_pembalik FROM lajur.koreksi_dokumen_biaya WHERE asal_id=%s',(source,)).fetchone()[0]
        journal=a.execute('SELECT jurnal_id FROM lajur.posting_dokumen_biaya WHERE id=%s',(target,)).fetchone()[0]
        assert sorted(lines(a,journal))==sorted([('5600',14100000,0),('1110',0,11100000),('2100',0,3000000)])
        after=all_rows(admin);expect(submit(client,path+'/ubah',edit),303);assert all_rows(admin)==after
        latest=expect(client.get(response.headers['location']),200).text
        assert number in latest and 'Versi 2' in latest and 'Rp30.000,00' in latest
        with patch.dict(os.environ,{'LAJUR_KOREKSI_DOKUMEN_ENABLED':'0'}):
            expect(client.get('/health'),200);expect(client.get(response.headers['location']+'/ubah'),404)
            assert 'versi 2' in expect(client.get('/biaya',params={'q':number}),200).text
        print('PASS one explicit correction303/replay, exact mixed GL cash111k/AP30k, root number/version/detail and flag-off aware readers',flush=True)
        # Simulate a missing helper only after all financial tests; restore its catalog name in finally.
        admin.execute('ALTER FUNCTION lajur.cek_kas_koreksi_dokumen_biaya(uuid,uuid) RENAME TO qa_temporary_cash_guard')
        try:
            assert mixed.installed(a) and not mixed.ready(a) and not gate.ready(a)
            expect(client.get('/health'),503)
        finally:admin.execute('ALTER FUNCTION lajur.qa_temporary_cash_guard(uuid,uuid) RENAME TO cek_kas_koreksi_dokumen_biaya')
        assert mixed.ready(a);expect(client.get('/health'),200)
        assert all_rows(admin)==after
        print('PASS missing-helper drift detected as installed/not-ready health503, restored health200; business data unchanged',flush=True)

if __name__=='__main__':checks()
