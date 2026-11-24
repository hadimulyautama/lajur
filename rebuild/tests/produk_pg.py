"""HTTP, browser and PostgreSQL acceptance on the disposable Linux CI database."""
import os
import sys
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
from app import db
from app.main import app
from kontak_pg import base, env, host, ledger_snapshot, login, loopback_web, origin, real


def submit(client, path, fields):
    return client.post(path, data=fields, headers={'Origin': origin}, follow_redirects=False)


def expect(response, status):
    assert response.status_code == status, (response.request.method, response.request.url.path,
                                            response.status_code, status)
    return response


def browser_checks():
    with loopback_web() as (port, pin), sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ['CHROME_BIN'], args=[
            '--no-sandbox', '--no-proxy-server', f'--host-resolver-rules=MAP {host} 127.0.0.1:{port}, MAP * ~NOTFOUND',
            '--ignore-certificate-errors-spki-list=' + pin])
        for width, height in ((390, 844), (1366, 900)):
            with browser.new_context(viewport={'width': width, 'height': height}, service_workers='block') as context:
                page = context.new_page()
                page.goto(origin + '/login')
                page.get_by_label('Email',exact=True).fill('admin-a@contoh.invalid')
                page.get_by_label('Kata sandi',exact=True).fill('synthetic-only-login-a-444')
                page.locator('button[type=submit]').press('Enter')
                page.wait_for_url(origin + '/draf')
                page.locator('a[href="/produk"]:visible').first.press('Enter')
                page.wait_for_url(origin + '/produk')
                page.locator('a[href="/produk/baru"]:visible').first.press('Enter')
                page.wait_for_url(origin + '/produk/baru',wait_until='load')
                sku = page.locator('input[name=sku]:enabled:visible')
                assert page.locator('[role=alert]:visible').count()==0, 'editor data failed to load'
                sku.wait_for()
                form = page.locator('form[method=post]').filter(has=sku)
                sku.fill('BROWSER-' + str(width))
                form.locator('[name=nama]').fill('Jasa sintetis ' + str(width))
                form.locator('select[name=jenis]').select_option('jasa')
                form.locator('[name=kategori]').fill('Jasa contoh')
                form.locator('input[name=dasar]').fill('jam')
                form.locator('[name=dijual]').check()
                form.locator('[name=jual]').fill('0')
                add_ratio = form.get_by_role('button',name='Tambah baris konversi')
                add_ratio.press('Enter')
                assert page.evaluate('document.activeElement.name')=='satuan_alt'
                form.get_by_role('button',name='Hapus baris').last.press('Enter')
                assert add_ratio.evaluate('(el)=>el===document.activeElement')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                with page.expect_response(lambda r: r.request.method=='POST' and '/produk/' in r.url) as saving:
                    form.get_by_role('button',name='Simpan produk',exact=True).press('Enter')
                assert saving.value.status == 303
                page.wait_for_url(origin + saving.value.header_value('location'),wait_until='load')
                page.locator('input[name=sku]:visible:enabled').wait_for()
                assert page.locator('input[name=nama]:visible:enabled').input_value() == 'Jasa sintetis ' + str(width)
                page.goto(origin + '/produk')
                page.locator('a:visible',has_text='Jasa sintetis ' + str(width)).first.wait_for()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        browser.close()
    print('PASS Chromium 390px and 1366px: keyboard navigation, save/reopen service, no page overflow')


def company_switch(admin, ca, cb, path, model):
    actors = [row[0] for row in admin.execute('SELECT pengguna_id FROM lajur.prinsipal ORDER BY role_name')]
    # Reuse the two disposable limited principals; model one staff member assigned to both.
    with admin.transaction():
        admin.execute("INSERT INTO lajur.keanggotaan VALUES (%s,%s,'admin',true)", (actors[0],cb))
        admin.execute("UPDATE lajur.prinsipal SET pengguna_id=%s WHERE role_name='lajur_pilot_b'",(actors[0],))
    staff = None
    try:
        staff = login('a')
        csrf = staff.cookies['lajur_csrf']
        expect(submit(staff,'/perusahaan',dict(company=ca,csrf=csrf)),303)
        assert 'Nama baru A' in expect(staff.get(path),200).text
        expect(submit(staff,'/perusahaan',dict(company=cb,csrf=csrf)),303)
        assert 'Barang contoh B' in expect(staff.get('/produk?q=SKU-AB'),200).text
        expect(submit(staff,path,dict(model,company=ca,csrf=csrf,revisi='4',nama='Tab lama')),409)
        expect(submit(staff,'/produk/satuan',dict(company=ca,csrf=csrf,kode='tab-lama',nama='Tab lama',dimensi='massa')),409)
        expect(submit(staff,path+'/status',dict(company=ca,csrf=csrf,revisi='4',aktif='0')),409)
        assert admin.execute("SELECT count(*) FROM lajur.produk WHERE nama='Tab lama'").fetchone()==(0,)
        assert admin.execute("SELECT count(*) FROM lajur.satuan WHERE kode='tab-lama'").fetchone()==(0,)
    finally:
        if staff is not None:
            expect(submit(staff,'/logout',{'csrf':staff.cookies['lajur_csrf']}),303)
        with admin.transaction():
            admin.execute("UPDATE lajur.prinsipal SET pengguna_id=%s WHERE role_name='lajur_pilot_b'",(actors[1],))
            admin.execute('DELETE FROM lajur.keanggotaan WHERE pengguna_id=%s AND perusahaan_id=%s',(actors[0],cb))


def main():
    with real(**base, autocommit=True) as admin, patch.dict(os.environ, dict(env, LAJUR_PRODUK_ENABLED='1')), patch.object(
            db.psycopg, 'connect', side_effect=lambda **kw: real(**dict(kw, hostaddr='127.0.0.1'))):
        a,b = login('a'), login('b')
        ca,cb = [str(v[0]) for v in admin.execute("SELECT perusahaan_id FROM lajur.prinsipal ORDER BY role_name")]
        headers_a = dict(csrf=a.cookies['lajur_csrf'], company=ca)
        headers_b = dict(csrf=b.cookies['lajur_csrf'], company=cb)
        expect(a.get('/health'),200)
        before = ledger_snapshot(admin)
        oversized=a.post('/produk/satuan',content=b'x'*66000,headers={'Content-Type':'application/x-www-form-urlencoded','Origin':origin})
        expect(oversized,413)
        expect(a.post('/produk/satuan',json={},headers={'Origin':origin}),415)
        empty = expect(a.get('/produk'),200)
        assert 'table' in empty.text and 'SKU' in empty.text
        add_unit = dict(headers_a,kode='karung',nama='Karung',dimensi='massa')
        for _ in range(2):
            expect(submit(a,'/produk/satuan',add_unit),303)
        expect(submit(b,'/produk/satuan',dict(add_unit,csrf=headers_b['csrf'])),409)
        assert 'Karung' not in b.get('/produk/satuan').text
        ident = uuid4()
        path = '/produk/' + str(ident)
        model = dict(headers_a,sku='SKU-AB',nama='Barang contoh A',jenis='barang',kategori='Bahan',
                     deskripsi='Contoh sintetis',dasar='kg',dijual='1',dibeli='1',jual='0',beli='',
                     akun_jual='4100',akun_beli='5600',aktif='1',revisi='0',
                     satuan_alt=['karung','g'],qty_satuan=['1','1000'],qty_dasar=['25','1'])
        expect(submit(a,path,dict(model,csrf='invalid')),403)
        bad = expect(submit(a,path,dict(model,satuan_alt=['l'],qty_satuan=['1'],qty_dasar=['1'])),422)
        assert 'Barang contoh A' in bad.text and 'SKU-AB' in bad.text
        for changes in [dict(satuan_alt=['g'],qty_satuan=['1'],qty_dasar=['1']),
                        dict(akun_jual='1110'),dict(akun_jual='4000'),dict(akun_beli='4100')]:
            expect(submit(a,path,dict(model,**changes)),422)
        assert not admin.execute('SELECT FROM lajur.produk WHERE id=%s',(ident,)).fetchall()
        for _ in range(2):
            expect(submit(a,path,model),303)
        assert admin.execute('SELECT jual,beli,dijual,dibeli FROM lajur.produk WHERE id=%s',(ident,)).fetchone()==(Decimal('0'),None,True,True)
        counted = admin.execute("""SELECT 2*qty_dasar/qty_satuan+0.125 FROM lajur.konversi_satuan
                                   WHERE perusahaan_id=%s AND produk_id=%s AND satuan='karung'""",(ca,ident)).fetchone()
        assert counted == (Decimal('50.125'),)
        second = uuid4()
        other_size = dict(model, sku='SKU-10',nama='Kemasan sepuluh',satuan_alt=['karung'],qty_satuan=['1'],qty_dasar=['10'])
        expect(submit(a,'/produk/'+str(second),other_size),303)
        assert admin.execute("SELECT qty_dasar FROM lajur.konversi_satuan WHERE satuan='karung' ORDER BY qty_dasar").fetchall()==[(10,),(25,)]
        reloaded = expect(login('a').get(path),200)
        assert 'Barang contoh A' in reloaded.text and 'karung' in reloaded.text
        assert 'Barang contoh A' not in b.get(path).text
        dup = submit(a,'/produk/'+str(uuid4()),dict(model,sku='sku-ab'))
        assert dup.status_code in (409,422)
        expect(submit(b,path,dict(model,csrf=headers_b['csrf'])),409)
        bmodel = dict(model,**headers_b,nama='Barang contoh B',satuan_alt=['g'],qty_satuan=['1000'],qty_dasar=['1'])
        expect(submit(b,path,dict(bmodel,revisi='1')),404)
        expect(submit(b,'/produk/'+str(uuid4()),bmodel),303)
        assert 'Barang contoh A' not in b.get('/produk?q=SKU-AB').text
        assert 'Barang contoh B' not in a.get('/produk?q=SKU-AB').text
        for _ in range(2):
            expect(submit(a,path,dict(model,revisi='1',nama='Nama baru A')),303)
        for rev,active in [(2,'0'),(3,'1')]:
            for _ in range(2):
                expect(submit(a,path+'/status',dict(headers_a,revisi=str(rev),aktif=active)),303)
            if active=='0':
                assert 'Nama baru A' not in a.get('/produk').text
                assert 'Nama baru A' in a.get('/produk?status=arsip').text
        expect(submit(a,path,dict(model,revisi='1',nama='Perubahan usang')),409)
        assert admin.execute("SELECT tindakan FROM lajur.audit_produk WHERE objek='produk' AND kunci=%s ORDER BY revisi",(str(ident),)).fetchall()==[
            ('tambah',),('ubah',),('arsip',),('aktifkan',)]
        # A failed audit must roll back the master change and its conversion rows in the same transaction.
        admin.execute("ALTER TABLE lajur.audit_produk ADD CONSTRAINT fixture_audit_hold CHECK (revisi<>5) NOT VALID")
        try:
            failed = submit(a,path,dict(model,revisi='4',nama='Harus batal'))
            assert 400<=failed.status_code<=599
        finally:
            admin.execute("ALTER TABLE lajur.audit_produk DROP CONSTRAINT fixture_audit_hold")
        assert admin.execute('SELECT nama,revisi FROM lajur.produk WHERE id=%s',(ident,)).fetchone()==('Nama baru A',4)
        admin.execute("UPDATE lajur.keanggotaan SET peran='viewer' WHERE perusahaan_id=%s",(ca,))
        try:
            expect(a.get('/produk'),403)
            expect(submit(a,path,dict(model,revisi='4')),403)
        finally:
            admin.execute("UPDATE lajur.keanggotaan SET peran='admin' WHERE perusahaan_id=%s",(ca,))
        admin.execute('GRANT UPDATE ON lajur.produk TO lajur_pilot_a')
        try:
            expect(a.get('/health'),503)
        finally:
            admin.execute('REVOKE UPDATE ON lajur.produk FROM lajur_pilot_a')
        with patch.dict(os.environ,{'LAJUR_PRODUK_ENABLED':'0'}):
            expect(a.get('/produk'),404)
            expect(submit(a,path,model),404)
            assert 'href="/produk"' not in a.get('/draf').text
        company_switch(admin, ca, cb, path, model)
        browser_checks()
        assert ledger_snapshot(admin)==before
        print('PASS PostgreSQL 18.7: per-SKU conversions and decimal quantities, blank vs zero, sale/purchase account validation')
        print('PASS tenant isolation, viewer and stale forms, archive/reactivate, idempotent audit, rollback, unchanged ledger')


def missing_schema():
    with patch.dict(os.environ,env), patch.object(db.psycopg,'connect',
            side_effect=lambda **kw: real(**dict(kw,hostaddr='127.0.0.1'))):
        client=TestClient(app,base_url=origin)
        with patch.dict(os.environ,{'LAJUR_PRODUK_ENABLED':'0'}):
            expect(client.get('/health'),200)
        with patch.dict(os.environ,{'LAJUR_PRODUK_ENABLED':'1'}):
            expect(client.get('/health'),503)
    print('PASS previous release remains healthy, enabling missing product schema fails closed')


if __name__=='__main__':
    if sys.argv[1:] == ['--before']:
        missing_schema()
    elif not sys.argv[1:]:
        main()
    else:
        raise SystemExit(2)
