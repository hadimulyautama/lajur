"""Targeted synthetic acceptance for the single explicit expense-save transaction."""
from datetime import date
from importlib import reload
import hashlib
import json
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

def form(html,rows,action='simpan_langsung'):
    markup=Markup(html)
    result={name:markup.find('input',name=name,type='hidden')[-1]['value'] for name in ('csrf','company','request_key','revisi')}
    result.update(nomor='',tanggal='2026-07-12',referensi='DIRECT-SYNTHETIC',aksi=action)
    for i,row in enumerate(rows,1):
        result.update({f'item[{i}][{k}]':','.join(v) if k=='tag' else v for k,v in row.items()})
    return result

with settings(),patch.dict(os.environ,{'LAJUR_DOKUMEN_BIAYA_ENABLED':'1','LAJUR_KOREKSI_ITEM_ENABLED':'1',
        'LAJUR_FAKTUR_JASA_ENABLED':'1','LAJUR_PPN_FAKTUR_JASA_ENABLED':'1'}),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
    assert admin.execute("SELECT current_setting('server_version_num')").fetchone()==('180007',)
    tax,version=uuid4(),uuid4()
    a.execute("""SELECT lajur.tambah_versi_pajak(%s,0,%s,'SINTETIS simpan langsung','beli',%s,
        %s,NULL,'terutang',11,'umum',1,1,'1291',
        'https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021','Konfigurasi sintetis',false)""",
        (tax,'SYN-DIRECT-'+tax.hex[:8].upper(),version,date(2026,7,1)))
    rows=[item(fid('pemasok-a'),jumlah='100000',mode_pajak='belum_termasuk',versi_pajak=str(version),kredit_ppn='masukan'),
          item(fid('pelanggan-a'),jumlah='111000',mode_pajak='termasuk',versi_pajak=str(version),kredit_ppn='beban'),
          item(fid('pemasok-a'),jumlah='200000',mode_bayar='terutang',akun_kas='',jatuh_tempo='2026-07-20')]
    app=reload(main).app
    client=TestClient(app,base_url=origin)
    expect(client.get('/login'),200)
    expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=client.cookies['lajur_login_csrf'])),303)
    before=digest(admin)
    response=expect(client.get('/biaya/dokumen/baru',follow_redirects=False),303)
    path=response.headers['location'];ident=path.split('/')[-1].split('?')[0]
    html=expect(client.get(path),200).text
    data=form(html,rows)
    preview=expect(submit(client,f'/biaya/dokumen/{ident}/pratinjau',dict(data,aksi='periksa')),200).json()
    assert preview['state']=='valid' and all(v in preview['html'] for v in ('Rp422.000,00','Rp222.000,00','Rp200.000,00'))
    assert digest(admin)==before
    expect(submit(client,f'/biaya/dokumen/{ident}',data),303)
    journal=a.execute('SELECT jurnal_id FROM lajur.posting_dokumen_biaya WHERE id=%s',(ident,)).fetchone()[0]
    expected=[('1291',1100000,0),('5600',41100000,0),('1110',0,22200000),('2100',0,20000000)]
    assert sorted(a.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s',(journal,)).fetchall())==sorted(expected)
    after=digest(admin)
    expect(submit(client,f'/biaya/dokumen/{ident}',data),303)
    assert digest(admin)==after
    expect(submit(client,f'/biaya/dokumen/{ident}',dict(data,referensi='CHANGED')),409)
    expect(submit(client,f'/biaya/dokumen/{uuid4()}',data),409)
    assert digest(admin)==after
    assert b.execute('SELECT id FROM lajur.draf_dokumen_biaya WHERE id=%s',(ident,)).fetchone() is None
    print('PASS real mixed save/post, exact GL, preview readonly, replay, payload/key conflict and tenant isolation',flush=True)

    # Draft save succeeds with an unavailable cash account; posting must fail AFTER save,
    # rolling back the entire composition including its revision/audit/number allocation.
    bad=[item(fid('pemasok-a'),akun_kas='999999')]
    response=expect(client.get('/biaya/dokumen/baru',follow_redirects=False),303)
    path=response.headers['location'];bad_id=path.split('/')[-1].split('?')[0]
    invalid=form(expect(client.get(path),200).text,bad)
    before=digest(admin)
    response=expect(submit(client,f'/biaya/dokumen/{bad_id}',invalid),422)
    assert '999999' in response.text and 'Isian tetap tersedia' in response.text
    assert digest(admin)==before
    expect(submit(client,f'/biaya/dokumen/{bad_id}',dict(invalid,aksi='simpan')),303)
    assert a.execute('SELECT revisi FROM lajur.draf_dokumen_biaya WHERE id=%s',(bad_id,)).fetchone()==(1,)
    assert a.execute('SELECT jurnal_id FROM lajur.posting_dokumen_biaya WHERE id=%s',(bad_id,)).fetchone() is None
    invalid['revisi']='1';invalid['request_key']=str(uuid4())
    before=digest(admin)
    expect(submit(client,f'/biaya/dokumen/{bad_id}',invalid),422)
    assert digest(admin)==before
    print('PASS failed posting rolls back new draft, number, audit and existing draft revision; legacy simpan remains draft-only',flush=True)

    forged=dict(invalid,company=str(uuid4()))
    expect(submit(client,f'/biaya/dokumen/{bad_id}',forged),409)
    expect(submit(client,f'/biaya/dokumen/{bad_id}',dict(invalid,csrf='bad')),403)
    assert digest(admin)==before
    print('PASS forged company/CSRF no mutation; no hosted data touched',flush=True)
