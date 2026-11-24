"""Contacts acceptance on the installed PostgreSQL 18.7 CI fixture only."""
import json
import os
import re
from base64 import b64decode, b64encode
from urllib.parse import urlsplit
from unittest.mock import patch
from uuid import UUID, uuid4

import psycopg
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
from app import db, kontak
from app.main import app

if os.environ.get('GITHUB_ACTIONS')!='true' or os.environ.get('LAJUR_CI_FIXTURE')!='synthetic-only':
    raise SystemExit('synthetic CI only')

host='lajur-ci.up.railway.app'
origin='https://'+host
ca=os.environ['LAJUR_CI_CA']
passwords={'lajur_pilot_a':'synthetic-only-role-a-222','lajur_pilot_b':'synthetic-only-role-b-333'}
base=dict(host='fixture.railway.internal',hostaddr='127.0.0.1',port=5432,dbname='postgres',
          sslmode='verify-full',sslrootcert=ca,user='postgres',password=os.environ['LAJUR_CI_PG_PASSWORD'])
env=dict(LAJUR_PUBLIC_HOST=host,LAJUR_CSRF_SECRET='synthetic-'+'x'*40,LAJUR_DB_HOST=base['host'],
         LAJUR_DB_NAME='postgres',LAJUR_DB_USER='lajur_pilot_identity',LAJUR_DB_PASSWORD='synthetic-only-identity-111',
         LAJUR_DB_CA=ca,LAJUR_POSTING_ENABLED='1',LAJUR_KONTAK_ENABLED='1',
         LAJUR_ROLE_PASSWORDS_JSON=json.dumps(passwords),RAILWAY_PROJECT_ID='5518c07b-e1c9-4876-ae5c-89ac304ca476',
         RAILWAY_ENVIRONMENT_ID='d88245f4-e0cc-4040-83ea-4ea6406ff50b',LAJUR_DB_SERVICE_ID='83038144-9a2f-47f7-9644-7346cea62ea6')
real=psycopg.connect


def login(suffix):
    client=TestClient(app,base_url=origin)
    assert client.get('/login').status_code==200
    response=client.post('/login',headers={'Origin':origin},follow_redirects=False,
        data={'email':'admin-'+suffix+'@contoh.invalid','password':'synthetic-only-login-'+suffix+'-'+('444' if suffix=='a' else '555'),
              'csrf':client.cookies.get('lajur_login_csrf')})
    assert response.status_code==303
    return client


def ledger_snapshot(admin):
    return [admin.execute('SELECT count(*) FROM lajur.'+table).fetchone()[0]
            for table in ('draf','jurnal','baris_jurnal','audit_posting')]


def browser_checks(selected):
    # Chromium renders actual FastAPI responses backed by the disposable database.
    # Intercept the synthetic host only; never send fixture cookies to the public network.
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(executable_path=os.environ['CHROME_BIN'],args=['--no-sandbox'])
        for width,height in ((390,844),(1366,900)):
            context=browser.new_context(viewport={'width':width,'height':height},service_workers='block')
            context.add_cookies([dict(name=c.name,value=c.value,url=origin,secure=True)
                                 for c in selected.cookies.jar if c.name.startswith('lajur_')])
            transport=TestClient(app,base_url=origin)
            def forward(route):
                req=route.request
                url=urlsplit(req.url)
                if url.hostname!=host:
                    route.abort()
                    return
                res=transport.request(req.method,req.url,headers=req.all_headers(),content=req.post_data_buffer,follow_redirects=False)
                route.fulfill(status=res.status_code,headers=dict(res.headers),body=res.content)
            context.route('**/*',forward)
            page=context.new_page()
            page.goto(origin+'/kontak/baru')
            page.locator('input[name=nama]:visible').fill('Contoh layar '+str(width))
            page.get_by_role('checkbox',name='Pelanggan',exact=True).check()
            sample=kontak.photo_url(b64encode(bytes([30,60,90])*96*96).decode()).split(',',1)[1]
            page.locator('input[type=file]:visible').set_input_files(
                {'name':'synthetic.png','mimeType':'image/png','buffer':b64decode(sample)})
            page.get_by_text('Foto siap disimpan.',exact=True).wait_for()

            section=page.locator('details:visible').filter(has=page.locator('summary',has_text='Rekening bank'))
            section.locator('summary').press('Enter')
            section.get_by_role('button',name='Tambah rekening bank').press('Enter')
            assert section.get_by_label('Nama bank',exact=True).count()==2
            assert page.evaluate('document.activeElement.name')=='bank_bank'
            section.get_by_role('button',name='Hapus baris').last.press('Enter')
            assert section.get_by_label('Nama bank',exact=True).count()==1
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.get_by_role('button',name='Simpan kontak').press('Enter')
            page.get_by_role('heading',name='Detail kontak').wait_for()
            assert page.locator('input[name=nama]:visible').input_value()=='Contoh layar '+str(width)
            assert page.get_by_role('img',name='Foto kontak').get_attribute('src').startswith('data:image/png;base64,')
            page.get_by_role('link',name='Kembali ke kontak').click()
            page.get_by_role('link',name='Contoh layar '+str(width)).wait_for()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            context.close()
        browser.close()
    print('PASS Chromium 390px and 1366px: keyboard add/remove bank, save and reopen, no horizontal page overflow')


def main():
    with real(**base,autocommit=True) as admin, patch.dict(os.environ,env), patch.object(
            db.psycopg,'connect',side_effect=lambda **kw: real(**dict(kw,hostaddr='127.0.0.1'))):
        assert TestClient(app,base_url=origin).get('/health').status_code==200
        before=ledger_snapshot(admin)
        clients=[login(suffix) for suffix in 'ab']
        a,b=clients
        ca,cb=[str(row[0]) for row in admin.execute('SELECT perusahaan_id FROM lajur.prinsipal ORDER BY role_name')]
        html=a.get('/kontak/baru').text
        ident=re.search(r'form method="post" action="/kontak/([a-f0-9-]+)"',html)[1]
        url='/kontak/'+ident
        data=dict(company=ca,csrf=a.cookies['lajur_csrf'],revisi='0',tipe=['pelanggan','pemasok','pegawai'],nama='Contoh <A>',
                  organisasi='Organisasi Sintetis',email='a@example.invalid',grup='Mitra uji',nomor='SYN-100',npwp='000000000000000',
                  akun_piutang='1110',maks_piutang='1000',pajak='1',jam_buka='08:00',lahir='2000-01-01')
        for prefix,spec in [('bank',{'bank':'Bank fiktif','cabang':'Cabang uji','pemilik':'Contoh','nomor':'00000'}),
                            ('kirim',dict(alamat='Gudang contoh',negara='Indonesia',provinsi='',kota='',kecamatan='',
                                          kelurahan='',kode_pos='00000',lintang='-1.1',bujur='100.2'))]:
            data.update({prefix+'_'+key:[value,value] for key,value in spec.items()})
        def post(client,path,payload):
            return client.post(path,data=payload,headers={'Origin':origin},follow_redirects=False)
        assert post(a,url,dict(data,csrf='wrong')).status_code==403
        invalid=post(a,url,dict(data,email='invalid'))
        assert invalid.status_code==422 and 'Contoh &lt;A&gt;' in invalid.text and 'Gudang contoh' in invalid.text
        assert post(a,url,dict(data,akun_piutang='5600')).status_code==422
        for _ in range(2): assert post(a,url,data).status_code==303
        assert post(a,url,dict(data,nama='Isi berbeda')).status_code==409
        saved=login('a').get(url).text
        assert all(s in saved for s in ['Contoh &lt;A&gt;','Bank fiktif','Gudang contoh','Mitra uji','100.2'])
        assert 'Contoh &lt;A&gt;' not in b.get(url).text
        assert 'Contoh &lt;A&gt;' in a.get('/kontak?q=SYN-100&tipe=pemasok').text
        assert 'Tidak ada kontak yang cocok' in a.get('/kontak?tipe=lainnya').text
        bdata=dict(data,company=cb,csrf=b.cookies['lajur_csrf'],nama='Contoh hanya B',akun_piutang='')
        assert post(b,'/kontak/'+str(uuid4()),bdata).status_code==303
        assert post(b,url,dict(bdata,revisi='1')).status_code==404
        assert post(b,url,dict(data,csrf=b.cookies['lajur_csrf'])).status_code==409
        duplicate=post(a,'/kontak/'+str(uuid4()),dict(data,nama='Nomor sama'))
        assert duplicate.status_code==422 and 'Nomor kontak sudah dipakai' in duplicate.text
        for payload in [dict(data,revisi='1',nama='Ubah sintetis'),dict(data,revisi='2',nama='Ubah sintetis',status='arsip')]:
            for _ in range(2): assert post(a,url,payload).status_code==303
        assert post(a,url,dict(data,revisi='1',nama='Usang')).status_code==409
        assert 'Ubah sintetis' not in a.get('/kontak').text
        assert 'Ubah sintetis' in a.get('/kontak?status=arsip').text
        assert post(a,url,dict(data,revisi='3',nama='Ubah sintetis')).status_code==303
        assert admin.execute('SELECT tindakan FROM lajur.audit_kontak WHERE kontak_id=%s ORDER BY revisi',(UUID(ident),)).fetchall()==[
            ('tambah',),('ubah',),('arsip',),('aktifkan',)]
        admin.execute("UPDATE lajur.keanggotaan SET peran='viewer' WHERE perusahaan_id=%s",(ca,))
        try:
            assert a.get('/kontak').status_code==403
            assert post(a,url,dict(data,revisi='4')).status_code==403
        finally:
            admin.execute("UPDATE lajur.keanggotaan SET peran='admin' WHERE perusahaan_id=%s",(ca,))
        admin.execute('GRANT UPDATE ON lajur.kontak TO lajur_pilot_a')
        try: assert a.get('/health').status_code==503
        finally: admin.execute('REVOKE UPDATE ON lajur.kontak FROM lajur_pilot_a')
        grup_id=admin.execute("SELECT id FROM lajur.grup_kontak WHERE perusahaan_id=%s AND nama='Mitra uji'",(ca,)).fetchone()[0]
        grup_url='/kontak/grup/'+str(grup_id)
        gp=dict(company=ca,csrf=a.cookies['lajur_csrf'],lama='Mitra uji',nama='Mitra aktif',aksi='ubah')
        assert post(a,grup_url,gp).status_code==303
        assert 'Mitra aktif' in a.get(url).text and 'Mitra aktif' not in b.get('/kontak/grup').text
        assert post(a,grup_url,dict(gp,lama='Mitra aktif',aksi='hapus')).status_code==409
        empty='/kontak/grup/'+str(uuid4())
        assert post(a,empty,dict(gp,lama='',nama='Grup kosong',aksi='tambah')).status_code==303
        assert post(a,empty,dict(gp,lama='Grup kosong',aksi='hapus')).status_code==303
        assert post(b,grup_url,dict(gp,company=cb,csrf=b.cookies['lajur_csrf'])).status_code==404
        browser_checks(a)
        assert ledger_snapshot(admin)==before
        print('PASS contact profiles, audit, replay, stale edit/company, viewer, isolation, mapping, archive, no ledger entries')


if __name__=='__main__':
    main()
