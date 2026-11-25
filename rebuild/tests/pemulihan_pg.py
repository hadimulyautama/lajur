"""Synthetic PostgreSQL and staff-browser recovery; no hosted credentials or writes."""
from importlib import reload
import hashlib
import os
from unittest.mock import patch
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
from app import main, web
from biaya_terutang_pg import settings
from kontak_pg import base, ledger_snapshot, real
from produk_pg import expect, submit
import kontak_pg

with settings(),patch.dict(os.environ,{'LAJUR_DOKUMEN_BIAYA_ENABLED':'1','LAJUR_KOREKSI_ITEM_ENABLED':'1',
        'LAJUR_FAKTUR_JASA_ENABLED':'1','LAJUR_PPN_FAKTUR_JASA_ENABLED':'1'}),real(**base,autocommit=True) as admin:
    assert admin.execute("SELECT current_setting('server_version_num')").fetchone()==('180007',)
    app=reload(main).app
    client=TestClient(app,base_url=kontak_pg.origin)
    before=ledger_snapshot(admin)
    for accept,kind in [('text/html','text/html'),('*/*','application/json'),('text/html;q=0,*/*','application/json')]:
        response=client.get('/biaya',headers={'Accept':accept})
        assert response.status_code==401 and kind in response.headers['content-type']
        assert response.headers['cache-control']=='no-store'
    for content,status in (('email=a&password=x&csrf=x'+'x'*17000,413),('email=a&%65mail=b&password=x&csrf=x',422)):
        response=client.post('/login',content=content,headers={'Content-Type':'application/x-www-form-urlencoded','Accept':'text/html'})
        assert response.status_code==status
        assert 'href="/login"' in response.text and 'role="alert"' in response.text
    assert ledger_snapshot(admin)==before

    # Failed attempts must commit even when the response is 401; a throttled email never hashes again.
    client.get('/login');csrf=client.cookies['lajur_login_csrf']
    email='qa-recovery-throttle@contoh.invalid'
    email_hash=hashlib.sha256(email.encode()).hexdigest()
    admin.execute('DELETE FROM lajur.percobaan_login WHERE email_hash=%s',(email_hash,))
    for attempt in range(1,6):
        expect(submit(client,'/login',dict(email=email,password='synthetic-wrong',csrf=csrf)),401)
        assert admin.execute('SELECT jumlah FROM lajur.percobaan_login WHERE email_hash=%s',(email_hash,)).fetchone()==(attempt,)
    with patch.object(web.sandi,'cocok',side_effect=AssertionError('Throttled email must not hash')):
        expect(submit(client,'/login',dict(email=email,password='synthetic-wrong',csrf=csrf)),401)
    assert admin.execute('SELECT jumlah FROM lajur.percobaan_login WHERE email_hash=%s',(email_hash,)).fetchone()==(6,)
    assert ledger_snapshot(admin)==before

    # A valid session can confirm logout even before it has selected a company. GET changes no session.
    expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',csrf=csrf)),303)
    session=web._hash(client.cookies['lajur_session'])
    admin.execute('UPDATE lajur.sesi SET perusahaan_id=NULL WHERE id_hash=%s',(session,))
    row=admin.execute('SELECT * FROM lajur.sesi WHERE id_hash=%s',(session,)).fetchone()
    assert 'href="/perusahaan">Tetap di Lajur' in expect(client.get('/keluar'),200).text
    expect(client.get('/perusahaan'),200)
    assert admin.execute('SELECT * FROM lajur.sesi WHERE id_hash=%s',(session,)).fetchone()==row
    expect(submit(client,'/logout',dict(csrf='wrong')),403)
    assert admin.execute('SELECT * FROM lajur.sesi WHERE id_hash=%s',(session,)).fetchone()==row
    expect(submit(client,'/logout',dict(csrf=client.cookies['lajur_csrf'])),303)
    assert admin.execute('SELECT * FROM lajur.sesi WHERE id_hash=%s',(session,)).fetchone() is None
    print('PASS HTML/JSON status parity, body bounds, committed throttle without sixth hash, and company-less explicit logout')

    with patch.object(kontak_pg,'app',app),kontak_pg.loopback_web() as (port,pin),sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ['CHROME_BIN'],args=[
            '--no-sandbox','--no-proxy-server',f'--host-resolver-rules=MAP {kontak_pg.host} 127.0.0.1:{port}, MAP * ~NOTFOUND',
            '--ignore-certificate-errors-spki-list='+pin])
        for width,height in ((390,844),(1366,900)):
            with browser.new_context(viewport={'width':width,'height':height},service_workers='block') as context:
                page=context.new_page();page.goto(kontak_pg.origin+'/biaya')
                page.get_by_role('heading',name='Silakan masuk',exact=True).wait_for()
                page.get_by_role('link',name='Masuk kembali',exact=True).press('Enter')
                page.get_by_label('Email',exact=True).fill('admin-a@contoh.invalid')
                page.get_by_label('Kata sandi',exact=True).fill('wrong-synthetic-password')
                with page.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/login')) as bad:
                    page.get_by_role('button',name='Masuk ke Lajur',exact=True).press('Enter')
                assert bad.value.status==401
                page.get_by_role('alert').wait_for()
                assert page.get_by_label('Email',exact=True).input_value()=='admin-a@contoh.invalid'
                assert page.get_by_label('Kata sandi',exact=True).input_value()==''
                assert 'wrong-synthetic-password' not in page.content()
                page.get_by_label('Kata sandi',exact=True).fill('synthetic-only-login-a-444')
                page.get_by_role('button',name='Masuk ke Lajur',exact=True).press('Enter')
                page.wait_for_url(kontak_pg.origin+'/draf')
                with page.expect_navigation(wait_until='load'):
                    page.get_by_role('link',name='Biaya',exact=True).press('Enter')
                page.locator('#loading-state').wait_for(state='hidden')
                assert page.locator('nav a[aria-current="page"]').count()==1
                assert page.locator('nav a[aria-current="page"]').inner_text()=='Biaya'
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                before_exit=ledger_snapshot(admin)
                page.locator('header').get_by_role('link',name='Keluar',exact=True).press('Enter')
                page.get_by_role('heading',name='Keluar dari Lajur?',exact=True).wait_for()
                assert ledger_snapshot(admin)==before_exit
                page.get_by_role('link',name='Tetap di Lajur',exact=True).press('Enter')
                page.wait_for_url(kontak_pg.origin+'/draf')
                page.locator('header').get_by_role('link',name='Keluar',exact=True).press('Enter')
                page.get_by_role('button',name='Keluar',exact=True).press('Enter')
                page.wait_for_url(kontak_pg.origin+'/login')
                page.goto(kontak_pg.origin+'/biaya')
                page.get_by_role('heading',name='Silakan masuk',exact=True).wait_for()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        browser.close()
    assert ledger_snapshot(admin)==before
    print('PASS Chromium390/1366: signed-out recovery, failed-login correction, active navigation, cancel and explicit logout without business mutations')
