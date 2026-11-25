"""PPN penjualan jasa: synthetic PostgreSQL only; does not issue tax invoices."""
from datetime import date, timedelta
from uuid import uuid4

import psycopg
from psycopg.types.json import Jsonb

from app.faktur_jasa import DETAIL, laporan
from biaya_terutang_pg import fid,limited,settings
from kontak_pg import base, ledger_snapshot,real

DATE=date(2026,5,12)
DUE=date(2026,5,28)
RECEIPT=date(2026,6,4)
CAT,VERSION,SUCCESSOR=uuid4(),uuid4(),uuid4()
CUSTOMER=fid('pelanggan-a')
TAX_SQL="""SELECT lajur.tambah_versi_pajak(%s,%s,'SYN-PPN-JASA','PPN jual sintetis','jual',
   %s,%s,NULL,'terutang',12,'nilai_lain',11,12,'2291',
   'https://jdih.kemenkeu.go.id/dok/pmk-131-tahun-2024','Konfigurasi sintetis 12 × 11/12',%s)"""


def denied(fn,*args):
    try:
        fn(*args)
    except psycopg.errors.InvalidParameterValue:
        pass
    else:
        raise AssertionError('Validasi harus menolak tanpa posting')


with settings(),real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
    assert admin.execute("SELECT current_database(),current_setting('server_version_num')").fetchone()==('postgres','180007')
    service,rev=a.execute("SELECT id,revisi FROM lajur.produk WHERE sku='JASA-FJ-001'").fetchone()
    a.execute(TAX_SQL,(CAT,0,VERSION,date(2026,5,1),False))
    def save(doc,mode,harga,version=VERSION,day=DATE):
        rows=[dict(produk=str(service),rev=str(rev),qty='1',harga=harga,mode_ppn=mode,versi_ppn=str(version))]
        return a.execute('SELECT lajur.simpan_faktur_jasa(%s,0,%s,%s,%s,%s,%s,%s)',
                           (doc,uuid4(),CUSTOMER,day,max(day,DUE),'Uji PPN',Jsonb(rows))).fetchone()[0]
    def post(doc,key=None):
        return a.execute('SELECT lajur.posting_faktur_jasa(%s,1,%s)',(doc,key or uuid4())).fetchone()[0]
    def lines(j):
        return a.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(j,)).fetchall()
    base_count=ledger_snapshot(admin)
    bad=uuid4()
    save(bad,'termasuk','1110000',uuid4())
    denied(post,bad)
    assert ledger_snapshot(admin)==base_count

    results=[]
    for mode,amount in [('termasuk','1110000'),('belum_termasuk','1000000')]:
        doc,key=uuid4(),uuid4()
        assert save(doc,mode,amount)==doc
        j=post(doc,key)
        assert post(doc,key)==j
        assert lines(j)==[('1200',111000000,0),('2291',0,11000000),('4100',0,100000000)]
        f=a.execute(DETAIL,(doc,)).fetchone()
        item=f[8][0]
        assert f[11:]==(111000000,111000000)
        assert (item['neto'],item['ppn'],item['nilai'])==(100000000,11000000,111000000)
        assert (item['data_ppn']['nominal'],item['data_ppn']['pembilang'],item['data_ppn']['penyebut'])==(12,11,12)
        assert item['data_ppn']['versi_id']==str(VERSION)
        assert b.execute(DETAIL,(doc,)).fetchone() is None
        results.append((doc,item))

    doc,snapshot=results[0]
    payment=a.execute("SELECT lajur.terima_faktur_jasa(%s,%s,%s,'1130',40000000)",
                      (doc,uuid4(),RECEIPT)).fetchone()[0]
    assert lines(payment)==[('1130',40000000,0),('1200',0,40000000)]
    report=next(row for row in laporan(a,RECEIPT)[0] if row[0]==doc)
    assert report[7:10]==(111000000,40000000,71000000)
    assert all(row[3]==0 for row in laporan(a,RECEIPT)[2])
    assert ledger_snapshot(admin)==[n+d for n,d in zip(base_count,(3,3,8,3),strict=True)]
    successor_date=date.today()+timedelta(days=30)
    a.execute(TAX_SQL,(CAT,1,SUCCESSOR,successor_date,True))
    stale=uuid4()
    save(stale,'belum_termasuk','1000000',VERSION,successor_date)
    denied(post,stale)
    assert a.execute(DETAIL,(doc,)).fetchone()[8][0]==snapshot
    assert not a.execute("SELECT has_function_privilege(current_user,'lajur.hitung_ppn_faktur_jasa(uuid,date,numeric,text,text)','EXECUTE')").fetchone()[0]
    print('PASS purchase-independent sales tax, gross/net, exact configured factor, replay, frozen snapshot, gross receivable and stale-configuration denial')

    from importlib import reload
    from unittest.mock import patch
    from fastapi.testclient import TestClient
    from playwright.sync_api import sync_playwright
    from produk_pg import submit,expect
    from test_pajak_stream import Markup
    from urllib.parse import urlsplit
    import app.main as main_module
    import kontak_pg
    import os

    with patch.dict(os.environ,{'LAJUR_FAKTUR_JASA_ENABLED':'1','LAJUR_PPN_FAKTUR_JASA_ENABLED':'1',
            'LAJUR_DOKUMEN_BIAYA_ENABLED':'1','LAJUR_KOREKSI_ITEM_ENABLED':'1'}):
        app=reload(main_module).app
        http=TestClient(app,base_url=kontak_pg.origin)
        expect(http.get('/health'),200)
        expect(http.get('/penjualan'),401)
        expect(http.get('/login'),200)
        expect(submit(http,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',
                                      csrf=http.cookies['lajur_login_csrf'])),303)
        visible=expect(http.get(f'/penjualan/{doc}'),200).text
        assert 'PPN Rp110.000,00' in visible and 'Sisa Rp710.000,00' in visible
        new=expect(http.get('/penjualan/baru',follow_redirects=False),303).headers['location']
        path=urlsplit(new).path
        source=expect(http.get(new),200).text.split('#loading-state,#page-scaffold{display:none}',1)[1]
        def ctx(html):
            result={}
            for k in ('csrf','company','rev','key'):
                item,=Markup(html).find('input',name=k,type='hidden')
                result[k]=item['value']
            return result
        payload=dict(ctx(source),pelanggan=str(CUSTOMER),tanggal=DATE.isoformat(),jatuh_tempo=DUE.isoformat(),
            ref='PPN HTTP',q='',aksi='simpan',**{'item[1][jasa]':f'{service}|{rev}','item[1][qty]':'1','item[1][harga]':'1110000',
            'item[1][mode_ppn]':'termasuk','item[1][versi_ppn]':str(VERSION)})
        expect(submit(http,path,payload),303)
        quote=expect(http.get(path+'/posting'),200).text
        assert 'Total Rp1.110.000,00' in quote and 'PPN Rp110.000,00' in quote
        with patch.dict(os.environ,{'LAJUR_PPN_FAKTUR_JASA_ENABLED':'0'}):
            assert 'PPN Rp110.000,00' in expect(http.get(f'/penjualan/{doc}'),200).text
            expect(submit(http,path+'/posting',dict(ctx(quote),aksi='posting')),409)
            assert 'Posting PPN dijeda' in expect(http.get(path+'/posting'),200).text
        expect(submit(http,path+'/posting',dict(ctx(quote),aksi='posting')),303)
        assert 'PPN Rp110.000,00' in expect(http.get(path),200).text

        before_browser=ledger_snapshot(admin)
        with patch.object(kontak_pg,'app',app),kontak_pg.loopback_web() as (port,pin),sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ['CHROME_BIN'],args=[
                '--no-sandbox','--no-proxy-server',f'--host-resolver-rules=MAP {kontak_pg.host} 127.0.0.1:{port}, MAP * ~NOTFOUND',
                '--ignore-certificate-errors-spki-list='+pin])
            for width,height in ((390,844),(1366,900)):
                with browser.new_context(viewport={'width':width,'height':height},service_workers='block') as context:
                    page=context.new_page()
                    page.goto(kontak_pg.origin+'/login')
                    page.get_by_label('Email',exact=True).fill('admin-a@contoh.invalid')
                    page.get_by_label('Kata sandi',exact=True).fill('synthetic-only-login-a-444')
                    page.locator('button[type=submit]').press('Enter')
                    page.wait_for_url(kontak_pg.origin+'/draf')
                    page.get_by_role('link',name='Penjualan',exact=True).press('Enter')
                    page.get_by_role('link',name='Tambah faktur jasa',exact=True).press('Enter')
                    page.locator('select[name=pelanggan]:visible:enabled').select_option(str(CUSTOMER))
                    page.locator('input[name=tanggal]:visible:enabled').fill(DATE.isoformat())
                    page.locator('input[name=jatuh_tempo]:visible:enabled').fill(DUE.isoformat())
                    page.locator('select[name="item[1][jasa]"]:visible:enabled').select_option(f'{service}|{rev}')
                    page.locator('input[name="item[1][qty]"]:visible:enabled').fill('1')
                    page.locator('input[name="item[1][harga]"]:visible:enabled').fill('1000000')
                    page.locator('select[name="item[1][mode_ppn]"]:visible:enabled').select_option('belum_termasuk')
                    page.locator('select[name="item[1][versi_ppn]"]:visible:enabled').select_option(str(VERSION))
                    page.get_by_role('button',name='Simpan draf',exact=True).press('Enter')
                    page.get_by_role('link',name='Periksa dan posting draf tersimpan').press('Enter')
                    page.get_by_text('Total Rp1.110.000,00',exact=True).wait_for()
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    page.get_by_role('link',name='Kembali ke draf').press('Enter')
                    assert page.locator('select[name="item[1][versi_ppn]"]:visible:enabled').input_value()==str(VERSION)
            browser.close()
        assert ledger_snapshot(admin)==before_browser
        print('PASS PPN preview and posting HTTP, unchanged readback when paused, Chromium 390/1366 and no posting when leaving preview')
