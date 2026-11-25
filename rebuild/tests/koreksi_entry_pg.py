"""Targeted synthetic entry point acceptance; no browser/full CI launcher."""
from datetime import date
from importlib import reload
import os
from unittest.mock import patch
from uuid import UUID,uuid4
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb
from biaya_terutang_pg import limited,settings
from kontak_pg import base,real,origin
from produk_pg import expect,submit
from test_pajak_stream import Markup
from koreksi_dokumen_pg import DAY,ap,all_rows,lines
from app import main,dokumen_biaya_koreksi as domain,dokumen_biaya_koreksi_gate as gate


def checks():
    flags=dict(LAJUR_DOKUMEN_BIAYA_ENABLED='1',LAJUR_KOREKSI_ITEM_ENABLED='1',LAJUR_FAKTUR_JASA_ENABLED='1',LAJUR_PPN_FAKTUR_JASA_ENABLED='1',LAJUR_KOREKSI_DOKUMEN_ENABLED='1')
    with settings(),patch.dict(os.environ,flags),real(**base,autocommit=True) as admin,limited('a') as a:
        assert gate.ready(a)
        root=uuid4();rows=[ap(111000),ap(111000)]
        revision=a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'EDIT-ENTRY-SYNTHETIC',%s)",(root,uuid4(),DAY,Jsonb(rows))).fetchone()[0]
        old_gl=a.execute('SELECT lajur.posting_multibaris_biaya(%s,%s,%s)',(root,revision,uuid4())).fetchone()[0]
        source=domain.info(a,root);number=source['nomor_akar'];old_lines=lines(a,old_gl)
        client=TestClient(reload(main).app,base_url=origin)
        expect(client.get('/health'),200);expect(client.get('/login'),200)
        expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=client.cookies['lajur_login_csrf'])),303)
        path='/biaya/dokumen/'+str(root);edit=path+'/ubah';before=all_rows(admin)
        listing=expect(client.get('/biaya',params={'q':number}),200).text;assert path in listing
        detail=expect(client.get(path),200).text;assert edit in detail
        html=expect(client.get(edit),200).text;markup=Markup(html)
        data={name:markup.find('input',name=name,type='hidden')[-1]['value'] for name in ('csrf','company','request_key','revisi','nomor','tanggal')}
        data.update(referensi='EDIT-ENTRY-SYNTHETIC',alasan='Perbaikan nilai entry sintetis',aksi='simpan_koreksi')
        for i,row in enumerate([ap(20000),ap(111000)],1):data.update({f'item[{i}][{k}]':','.join(v) if k=='tag' else v for k,v in row.items()})
        preview=expect(submit(client,edit+'/pratinjau',dict(data,aksi='periksa')),200).json()
        assert preview['can_save'] and 'Rp222.000,00' in preview['html'] and 'Rp131.000,00' in preview['html']
        assert all_rows(admin)==before
        bad=expect(submit(client,edit,dict(data,alasan='')),422);assert '20000' in bad.text and all_rows(admin)==before
        expect(submit(client,edit,dict(data,tanggal='2026-07-13')),422);assert all_rows(admin)==before
        expect(submit(client,edit,dict(data,company=str(uuid4()))),409);assert all_rows(admin)==before
        expect(submit(client,edit,dict(data,csrf='invalid')),403);assert all_rows(admin)==before
        print('PASS entry list/detail/edit/readonly preview, reason+locked date+CSRF+company rejection preserving business data',flush=True)
        response=expect(submit(client,edit,data),303);target=UUID(response.headers['location'].split('/')[-1]);meta=domain.info(a,target)
        assert meta['akar']==root and meta['versi']==2
        event=a.execute('SELECT jurnal_pembalik FROM lajur.koreksi_dokumen_biaya WHERE asal_id=%s',(root,)).fetchone()[0]
        assert lines(a,event)==[(code,credit,debit) for code,debit,credit in old_lines]
        after=all_rows(admin);expect(submit(client,edit,data),303);assert all_rows(admin)==after
        history=expect(client.get(path),200).text;assert 'tidak lagi menjadi utang aktif' in history and '/item/1/bayar' not in history
        assert 'Versi 2' in expect(client.get(response.headers['location']),200).text
        listing=expect(client.get('/biaya',params={'q':number}),200).text;assert str(target) in listing and 'versi 2' in listing
        expect(client.get(path+'/item/1/bayar'),200);assert all_rows(admin)==after
        # Create version3 for report contract checks; same form identity stays physical source revision1.
        next_rows=[ap(21000),ap(111000)]
        a.execute('SELECT lajur.ubah_dokumen_biaya(%s,1,%s,%s,%s,%s)',(target,uuid4(),'EDIT-ENTRY-SYNTHETIC',Jsonb(next_rows),'Koreksi kedua fixture laporan'))
        print('PASS one explicit edit303, exact reverse, replay no mutation, root number/version history, old payment link blocked; setup version3 AP132k',flush=True)
        with patch.dict(os.environ,{'LAJUR_KOREKSI_DOKUMEN_ENABLED':'0'}):
            expect(client.get('/health'),200);expect(client.get(edit),404)
            assert 'versi 3' in expect(client.get('/biaya',params={'q':number}),200).text
        print('PASS write flag-off denies edit while lineage-aware list and health remain correct',flush=True)

if __name__=='__main__':checks()
