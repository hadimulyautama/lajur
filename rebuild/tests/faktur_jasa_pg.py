"""Faktur/piutang jasa pada fixture CI disposable; dilarang terhadap Beta live."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from app.faktur_jasa import DETAIL, laporan
from biaya_terutang_pg import fid, limited, settings
from kontak_pg import base, ledger_snapshot, login, real
from produk_pg import expect, submit

START=date(2026,5,12)
DUE=date(2026,5,27)
PAID=date(2026,6,4)
CUSTOMER=fid('pelanggan-a')
SERVICE=uuid4()


def save(c,ident,key,items,customer=CUSTOMER,rev=0):
    return c.execute('SELECT lajur.simpan_faktur_jasa(%s,%s,%s,%s,%s,%s,%s,%s)',
                     (ident,rev,key,customer,START,DUE,'Jasa contoh',Jsonb(items))).fetchone()[0]


def post(c,doc,key,rev=1):
    return c.execute('SELECT lajur.posting_faktur_jasa(%s,%s,%s)',(doc,rev,key)).fetchone()[0]


def receive(c,doc,key,amount=40000000,day=PAID,bank='1130'):
    return c.execute('SELECT lajur.terima_faktur_jasa(%s,%s,%s,%s,%s)',(doc,key,day,bank,amount)).fetchone()[0]


def rejects(fn,*args,code='P0003'):
    try:
        fn(*args)
    except psycopg.Error as exc:
        assert exc.sqlstate==code,(exc.sqlstate,str(exc))
    else:
        raise AssertionError('Operasi seharusnya ditolak')


with settings(),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
    assert admin.execute("SELECT current_database(),current_setting('server_version_num')").fetchone()==('postgres','180007')
    client=login('a')
    ca=a.execute('SELECT perusahaan_id FROM lajur.konteks()').fetchone()[0]
    product_path=f'/produk/{SERVICE}'
    product=dict(company=str(ca),csrf=client.cookies['lajur_csrf'],sku='JASA-FJ-001',nama='Jasa contoh A',
        jenis='jasa',kategori='Jasa',deskripsi='Data sintetis',dasar='jam',dijual='1',jual='500000',
        beli='',akun_jual='4100',akun_beli='',aktif='1',revisi='0')
    expect(submit(client,product_path,product),303)
    service=[dict(produk=str(SERVICE),rev='1',qty='2',harga='500000')]
    doc,draft_key,post_key,paid_key=uuid4(),uuid4(),uuid4(),uuid4()
    start_led=ledger_snapshot(admin)
    assert save(a,doc,draft_key,service)==doc
    assert save(a,doc,draft_key,service)==doc
    assert a.execute(DETAIL,(doc,)).fetchone()[1]=='FJ-2026-1'
    assert laporan(a,START)[0]==[] and ledger_snapshot(admin)==start_led
    rejects(save,b,uuid4(),uuid4(),service,CUSTOMER,code='22023')
    rejects(receive,a,doc,uuid4())
    rejects(post,b,doc,uuid4())
    rejects(post,a,doc,draft_key)
    receipt=post(a,doc,post_key)
    assert post(a,doc,post_key)==receipt
    def lines(j):
        return a.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(j,)).fetchall()
    assert lines(receipt)==[('1200',100000000,0),('4100',0,100000000)]
    rejects(post,a,doc,uuid4())
    rejects(receive,a,doc,uuid4(),1,date(2026,5,11),code='22023')
    payment=receive(a,doc,paid_key)
    assert receive(a,doc,paid_key)==payment
    assert lines(payment)==[('1130',40000000,0),('1200',0,40000000)]
    rejects(receive,a,doc,paid_key,1)
    rejects(receive,a,doc,uuid4(),61000000)
    before,_,recon=laporan(a,date(2026,6,3))
    assert before[0][9]==100000000 and recon==[('1200',100000000,100000000,0)]
    rows,aging,recon=laporan(a,PAID)
    assert rows[0][9]==60000000 and aging==(0,60000000,0,0,0) and recon==[('1200',60000000,60000000,0)]
    assert laporan(b,PAID)==([],(0,0,0,0,0),[])
    assert a.execute(DETAIL,(doc,)).fetchone()[12]==60000000
    assert ledger_snapshot(admin)==[x+y for x,y in zip(start_led,(2,2,4,2),strict=True)]

    stale=uuid4()
    save(a,stale,uuid4(),service)
    expect(submit(client,product_path,dict(product,revisi='1',nama='Jasa berganti nama')),303)
    rejects(post,a,stale,uuid4(),code='22023')
    assert a.execute(DETAIL,(doc,)).fetchone()[8][0]['nama']=='Jasa contoh A'
    assert not a.execute("SELECT has_table_privilege(current_user,'lajur.faktur_jasa','INSERT,UPDATE,DELETE')").fetchone()[0]

    def race(key):
        with limited('a') as conn:
            try:
                return receive(conn,doc,key,50000000)
            except psycopg.errors.TooManyRows:
                return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        hits=list(pool.map(race,(uuid4(),uuid4())))
    assert sum(1 for x in hits if x is not None)==1
    assert laporan(a,PAID)[0][0][9]==10000000
    print('PASS jasa without inventory, one sale and one receipt, as-of Rp600.000, aging, GL reconciliation, tenant scope, freeze and racing payments')

    from importlib import reload
    from unittest.mock import patch
    from fastapi.testclient import TestClient
    from playwright.sync_api import sync_playwright
    import os
    import app.main as main_module
    import kontak_pg
    from test_pajak_stream import Markup
    from urllib.parse import urlsplit

    with patch.dict(os.environ,{'LAJUR_FAKTUR_JASA_ENABLED':'1','LAJUR_DOKUMEN_BIAYA_ENABLED':'1',
                                'LAJUR_KOREKSI_ITEM_ENABLED':'1'}):
        prod_app=reload(main_module).app
        http=TestClient(prod_app,base_url=kontak_pg.origin)
        expect(http.get('/health'),200)
        expect(http.get('/penjualan'),401)
        expect(http.get('/login'),200)
        expect(submit(http,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',
                                      csrf=http.cookies['lajur_login_csrf'])),303)
        assert 'Tambah faktur jasa' in expect(http.get('/penjualan'),200).text
        assert 'Rp100.000,00' in expect(http.get('/penjualan/piutang?sampai=2026-06-04'),200).text
        new=expect(http.get('/penjualan/baru',follow_redirects=False),303).headers['location']
        path=urlsplit(new).path
        def context(markup):
            values={}
            for name in ('csrf','company','rev','key'):
                result,=Markup(markup).find('input',name=name,type='hidden')
                values[name]=result['value']
            return values
        form=expect(http.get(new),200).text.split('#loading-state,#page-scaffold{display:none}',1)[1]
        data=dict(context(form),pelanggan=str(CUSTOMER),tanggal=START.isoformat(),jatuh_tempo=DUE.isoformat(),ref='Draf HTTP',
                  q='',aksi='simpan',**{'item[1][jasa]':str(SERVICE)+'|2','item[1][qty]':'2','item[1][harga]':'500000'})
        http_before=ledger_snapshot(admin)
        expect(submit(http,path,data),303)
        assert ledger_snapshot(admin)==http_before
        confirm=expect(http.get(path+'/posting'),200)
        expect(submit(http,path+'/posting',dict(context(confirm.text),aksi='posting')),303)
        posted=expect(http.get(path),200).text
        pay=dict(context(posted),aksi='terima',tanggal=PAID.isoformat(),rekening='1130',jumlah='1250000')
        rejected=expect(submit(http,path+'/terima',pay),409)
        assert 'value="1250000"' in rejected.text
        pay['jumlah']='400000'
        expect(submit(http,path+'/terima',pay),303)
        assert 'Rp600.000,00' in expect(http.get(path),200).text

        before_browser=ledger_snapshot(admin)
        with patch.object(kontak_pg,'app',prod_app),kontak_pg.loopback_web() as (port,pin),sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ['CHROME_BIN'],args=[
                '--no-sandbox','--no-proxy-server',f'--host-resolver-rules=MAP {kontak_pg.host} 127.0.0.1:{port}, MAP * ~NOTFOUND',
                '--ignore-certificate-errors-spki-list='+pin])
            for width,height in ((390,844),(1366,900)):
                with browser.new_context(viewport={'width':width,'height':height},service_workers='block') as ctx:
                    page=ctx.new_page()
                    page.goto(kontak_pg.origin+'/login')
                    page.get_by_label('Email',exact=True).fill('admin-a@contoh.invalid')
                    page.get_by_label('Kata sandi',exact=True).fill('synthetic-only-login-a-444')
                    page.locator('button[type=submit]').press('Enter')
                    page.wait_for_url(kontak_pg.origin+'/draf')
                    page.get_by_role('link',name='Penjualan',exact=True).press('Enter')
                    page.get_by_role('link',name='Tambah faktur jasa',exact=True).press('Enter')
                    page.locator('select[name=pelanggan]:visible:enabled').select_option(str(CUSTOMER))
                    def fill(index,qty,amount):
                        page.locator(f'select[name="item[{index}][jasa]"]:visible:enabled').select_option(str(SERVICE)+'|2')
                        page.locator(f'input[name="item[{index}][qty]"]:visible:enabled').fill(qty)
                        page.locator(f'input[name="item[{index}][harga]"]:visible:enabled').fill(amount)
                    fill(1,'2','500000')
                    page.get_by_role('button',name='Tambah jasa',exact=True).press('Enter')
                    fill(2,'1','500000')
                    page.get_by_role('button',name='Simpan draf',exact=True).press('Enter')
                    page.get_by_role('link',name='Periksa dan posting draf tersimpan').wait_for()
                    assert page.locator('input[name="item[2][qty]"]:visible:enabled').input_value()=='1'
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            browser.close()
        assert ledger_snapshot(admin)==before_browser
        print('PASS real app health, HTTP draft/confirm/receive/aging and keyboard Chromium 390/1366')
