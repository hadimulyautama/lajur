"""Verify multibaris reversals on the existing, disposable CI fixture."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from importlib import reload
from unittest.mock import patch
from uuid import UUID, uuid4
import os

import psycopg
from fastapi.testclient import TestClient
import app.main as main_module
from app.dokumen_biaya_laporan import pengakuan
from biaya_terutang_pg import limited, settings
from kontak_pg import base, ledger_snapshot, origin, real
from produk_pg import expect, submit
from test_pajak_stream import Markup

DAY=date(2026,7,1)
SQL='SELECT lajur.balik_pembayaran_item_biaya(%s,%s,%s,%s,%s)'


def reverse(c,doc,payment,key,day=DAY,reason='Salah pencatatan'):
    return c.execute(SQL,(doc,payment,key,day,reason)).fetchone()[0]


def fail(fn,*args,code='P0003'):
    try:
        fn(*args)
    except psycopg.Error as exc:
        assert exc.sqlstate==code, (exc.sqlstate,str(exc))
    else:
        raise AssertionError('Harus menolak tanpa membuat jurnal')


def pay(c,doc,ordinal,key,day=DAY):
    return c.execute("SELECT lajur.bayar_item_biaya(%s,%s::smallint,%s,%s,'1110',3000000)",
                     (doc,ordinal,key,day)).fetchone()[0]


with settings(),patch.dict(os.environ,{'LAJUR_DOKUMEN_BIAYA_ENABLED':'1','LAJUR_KOREKSI_ITEM_ENABLED':'1'}), \
        real(**base,autocommit=True) as admin, limited('a') as a, limited('b') as b:
    assert admin.execute("SELECT current_database(),current_setting('server_version_num')").fetchone()==('postgres','180007')
    original,doc=a.execute("SELECT jurnal_id,dokumen_id FROM lajur.pembayaran_item_biaya WHERE urutan=3 AND jumlah=3000000").fetchone()
    before=ledger_snapshot(admin)
    def book(ident):
        return a.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(ident,)).fetchall()
    old=book(original)
    fail(reverse,b,doc,original,uuid4())
    fail(reverse,a,doc,original,uuid4(),date(2026,6,23),code='22023')
    fail(reverse,a,doc,original,uuid4(),DAY,' ',code='22023')
    fail(reverse,a,uuid4(),original,uuid4())
    ca=a.execute('SELECT perusahaan_id FROM lajur.konteks()').fetchone()[0]
    period=admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s AND %s BETWEEN awal AND akhir AND terbuka RETURNING id',
                         (ca,DAY)).fetchone()[0]
    try:
        fail(reverse,a,doc,original,uuid4(),code='P0001')
    finally:
        admin.execute('UPDATE lajur.periode SET terbuka=true WHERE id=%s',(period,))
    assert ledger_snapshot(admin)==before

    app=reload(main_module).app
    c=TestClient(app,base_url=origin)
    expect(c.get('/health'),200)
    path=f'/biaya/dokumen/{doc}/pembayaran/{original}/koreksi'
    expect(c.get(path),401)
    expect(c.get('/login'),200)
    expect(submit(c,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',
                                csrf=c.cookies['lajur_login_csrf'])),303)
    screen=expect(c.get(path),200)
    assert 'tidak mengembalikan dana' in screen.text
    field,=Markup(screen.text).find('input',name='request_key',type='hidden')
    key=UUID(field['value'])
    payload=dict(csrf=c.cookies['lajur_csrf'],request_key=str(key),company=str(ca),tanggal=DAY.isoformat(),
                 alasan='Salah pencatatan')
    expect(submit(c,path,dict(payload,company=str(uuid4()))),409)
    expect(submit(c,path,payload),303)
    journal=reverse(a,doc,original,key)
    assert book(original)==old and book(journal)==[('1110',3000000,0),('2100',0,3000000)]
    assert ledger_snapshot(admin)==[x+y for x,y in zip(before,(1,1,2,1),strict=True)]
    fail(reverse,a,doc,original,uuid4())
    fail(reverse,a,doc,original,key,DAY,'Pembayaran berbeda')
    historical, comparison=pengakuan(a,date(2026,6,30))
    assert [x[10] for x in historical]==[8100000,11100000] and comparison==[('2100',19200000,19200000,0)]
    after,comparison=pengakuan(a,DAY)
    assert [x[10] for x in after]==[11100000,11100000] and comparison==[('2100',22200000,22200000,0)]
    assert pengakuan(b,DAY)==([],[])
    assert 'Dibalik' in expect(c.get(f'/biaya/dokumen/{doc}'),200).text
    with patch.dict(os.environ,{'LAJUR_KOREKSI_ITEM_ENABLED':'0'}):
        expect(c.get(path),404)
        assert 'Dibalik' in expect(c.get(f'/biaya/dokumen/{doc}'),200).text
        assert pengakuan(a,DAY)==(after,comparison)
    fail(pay,a,doc,3,uuid4(),date(2026,6,30),code='22023')
    renewed=pay(a,doc,3,uuid4())
    assert renewed!=journal
    new_original=pay(a,doc,4,uuid4())
    def concurrent(k):
        with limited('a') as conn:
            try:
                return reverse(conn,doc,new_original,k)
            except psycopg.errors.TooManyRows:
                return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        done=list(pool.map(concurrent,(uuid4(),uuid4())))
    assert sum(x is not None for x in done)==1
    assert pengakuan(a,DAY)[1]==[('2100',19200000,19200000,0)]
    assert a.execute("SELECT has_table_privilege(current_user,'lajur.koreksi_pembayaran_item','INSERT,UPDATE,DELETE')").fetchone()==(False,)
    print('PASS explicit reversal, original preserved, one journal, cutoff, company/CSRF, disabled writes, replacement, concurrent replay')

    from playwright.sync_api import sync_playwright
    import kontak_pg
    before_browser=ledger_snapshot(admin)
    with patch.object(kontak_pg,'app',app),kontak_pg.loopback_web() as (port,pin),sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ['CHROME_BIN'],args=[
            '--no-sandbox','--no-proxy-server',f'--host-resolver-rules=MAP {kontak_pg.host} 127.0.0.1:{port}, MAP * ~NOTFOUND',
            '--ignore-certificate-errors-spki-list='+pin])
        for width,height in ((390,844),(1366,900)):
            with browser.new_context(viewport={'width':width,'height':height},service_workers='block') as ctx:
                page=ctx.new_page()
                page.goto(origin+'/login')
                page.get_by_label('Email',exact=True).fill('admin-a@contoh.invalid')
                page.get_by_label('Kata sandi',exact=True).fill('synthetic-only-login-a-444')
                page.locator('button[type=submit]').press('Enter')
                page.wait_for_url(origin+'/draf')
                page.goto(origin+f'/biaya/dokumen/{doc}')
                page.get_by_role('link',name='Koreksi pembayaran item 3',exact=True).press('Enter')
                page.get_by_label('Alasan koreksi',exact=True).fill('Uji pembatalan tanpa menulis')
                assert page.get_by_role('button',name='Posting jurnal balik').is_visible()
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                page.get_by_role('link',name='Kembali ke dokumen').press('Enter')
                page.get_by_text('Riwayat pembayaran',exact=True).wait_for()
        browser.close()
    assert ledger_snapshot(admin)==before_browser
    print('PASS Chromium 390/1366 keyboard correction and cancel without an implicit transaction')
