"""Satu jurnal dan rincian per penerima. Fixture CI sintetis, tidak ada deploy."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb

from app.dokumen_biaya_laporan import pengakuan
from app.dokumen_biaya_draf_web import router as expense_test_router
from app.main import app
from test_pajak_stream import Markup
from biaya_terutang_pg import fid, limited, settings
from kontak_pg import base, ledger_snapshot, login, real
from produk_pg import expect, submit
from test_dokumen_biaya import item

DATE = date(2026, 6, 11)
FIRST = fid('pemasok-a')
SECOND = fid('pemasok-multibaris-a')

def save(c, ident, key, rows, day=DATE):
    return c.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'Posting contoh',%s)",
                     (ident,key,day,Jsonb(rows))).fetchone()[0]

def post(c, ident, key, revision=1):
    return c.execute('SELECT lajur.posting_multibaris_biaya(%s,%s,%s)',(ident,revision,key)).fetchone()[0]

def rejected(operation, *args, allowed=('P0003',)):
    try:
        operation(*args)
    except psycopg.Error as exc:
        assert exc.sqlstate in allowed, (exc.sqlstate,str(exc))
    else:
        raise AssertionError('Operasi harus ditolak')

def payable(payee, due, tag, money='111000'):
    return item(payee, akun_kas='', mode_bayar='terutang', jatuh_tempo=due, jumlah=money, tag=[tag])

def racing_post(doc, key):
    with limited('a') as conn:
        try:
            return post(conn,doc,key)
        except psycopg.errors.TooManyRows:
            return None

app.include_router(expense_test_router)
with settings(), real(**base,autocommit=True) as admin, limited('a') as a, limited('b') as b:
    assert admin.execute("SELECT current_database(),current_setting('server_version_num')").fetchone()==('postgres','180007')
    client=login('a')
    company=a.execute('SELECT perusahaan_id FROM lajur.konteks()').fetchone()[0]
    expect(submit(client,'/kontak/'+str(SECOND),dict(csrf=client.cookies['lajur_csrf'],
        company=str(company),tipe='pemasok',nama='QA Pemasok Kedua',revisi='0')),303)

    before=ledger_snapshot(admin)
    doc, save_key, post_key=uuid4(),uuid4(),uuid4()
    rows=[item(FIRST, jumlah='100000', akun_kas='1110'),
          item(fid('pelanggan-a'), akun_kas='1130', jumlah='75000'),
          payable(FIRST,'2026-06-20','perkakas'),payable(SECOND,'2026-06-29','perawatan')]
    assert save(a,doc,save_key,rows)==1
    assert ledger_snapshot(admin)==before
    assert pengakuan(a,DATE)==([],[])
    rejected(post,b,doc,uuid4())
    rejected(post,a,doc,save_key)
    rejected(post,a,doc,uuid4(),2)
    journal=post(a,doc,post_key)
    assert post(a,doc,post_key)==journal
    rejected(post,a,doc,uuid4())
    assert ledger_snapshot(admin)==[x+y for x,y in zip(before,(1,1,4,1),strict=True)]
    assert a.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(journal,)).fetchall()==[
        ('5600',39700000,0),('1110',0,10000000),('1130',0,7500000),('2100',0,22200000)]
    assert pengakuan(a,date(2026,6,10))==([],[])
    assert pengakuan(b,DATE)==([],[])
    line_rows, control=pengakuan(a,DATE)
    assert [(r[0],r[4],r[5].isoformat(),r[7]) for r in line_rows]==[
        (FIRST,3,'2026-06-20',11100000), (SECOND,4,'2026-06-29',11100000)]
    assert control==[('2100',22200000,22200000,0)]
    assert a.execute('SELECT tag FROM lajur.item_dokumen_biaya WHERE dokumen_id=%s AND mode_bayar=%s ORDER BY urutan',
                     (doc,'terutang')).fetchall()==[(['perkakas'],),(['perawatan'],)]
    rejected(lambda: a.execute("""SELECT lajur.simpan_draf_dokumen_biaya(%s,1,%s,'',%s,'Edit setelah posting',%s)""",
                               (doc,uuid4(),DATE,Jsonb(rows))).fetchone())
    for role in ('a','b'):
        with limited(role) as conn:
            assert conn.execute("""SELECT has_table_privilege(current_user,
                'lajur.item_dokumen_biaya','INSERT,UPDATE,DELETE')""").fetchone()==(False,)

    def pay(conn, document, ordinal, key, amount=3000000, day=date(2026, 6, 24), account='1110'):
        return conn.execute('SELECT lajur.bayar_item_biaya(%s,%s::smallint,%s,%s,%s,%s)',
                            (document,ordinal,key,day,account,amount)).fetchone()[0]

    no_payment=ledger_snapshot(admin)
    key=uuid4()
    rejected(pay,b,doc,3,uuid4())
    rejected(pay,a,doc,1,uuid4())  # Cash item is not payable.
    rejected(pay,a,doc,3,uuid4(),3000000,date(2026,6,10),allowed=('22023',))
    assert ledger_snapshot(admin)==no_payment
    url=f'/biaya/dokumen/{doc}/item/3/bayar'
    form=expect(client.get(url),200)
    assert 'Tidak memindahkan uang' in form.text
    token,=Markup(form.text).find('input',name='request_key',type='hidden')
    key=UUID(token['value'])
    ca=a.execute('SELECT perusahaan_id FROM lajur.konteks()').fetchone()[0]
    recorded=expect(submit(client,url,dict(csrf=client.cookies['lajur_csrf'],company=str(ca),
          request_key=str(key),tanggal='2026-06-24',rekening='1110',jumlah='30000')),303)
    assert recorded.headers['location']==f'/biaya/dokumen/{doc}'
    paid=a.execute('SELECT jurnal_id FROM lajur.pembayaran_item_biaya WHERE permintaan_id=%s',(key,)).fetchone()[0]
    assert pay(a,doc,3,key)==paid
    rejected(pay,a,doc,4,key)
    rejected(pay,a,doc,3,uuid4(),8200000)
    assert ledger_snapshot(admin)==[x+y for x,y in zip(no_payment,(1,1,2,1),strict=True)]
    assert a.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(paid,)).fetchall()==[
        ('2100',3000000,0),('1110',0,3000000)]
    dated, comparison=pengakuan(a,date(2026,6,23))
    assert [x[10] for x in dated]==[11100000,11100000]
    assert comparison==[('2100',22200000,22200000,0)]
    current, comparison=pengakuan(a,date(2026,6,24))
    assert [(x[0],x[9],x[10]) for x in current]==[(FIRST,3000000,8100000),(SECOND,0,11100000)]
    assert comparison==[('2100',19200000,19200000,0)]
    assert pengakuan(b,date(2026,6,24))==([],[])
    assert not a.execute("SELECT has_table_privilege(current_user,'lajur.pembayaran_item_biaya','INSERT,UPDATE,DELETE')").fetchone()[0]
    print('PASS payment applied to one item, historical balances, separate second payee and net ledger reconciliation')
    before_invalid=ledger_snapshot(admin)
    tax_doc=uuid4()
    save(a,tax_doc,uuid4(),[item(FIRST,mode_pajak='termasuk',versi_pajak=str(uuid4()))])
    rejected(post,a,tax_doc,uuid4(),allowed=('22023',))
    assert ledger_snapshot(admin)==before_invalid
    invalid=uuid4()
    save(a,invalid,uuid4(),[item(FIRST,akun_kas='2100')])
    rejected(post,a,invalid,uuid4(),allowed=('22023',))
    assert ledger_snapshot(admin)==before_invalid

    closed=uuid4()
    save(a,closed,uuid4(),[item(FIRST)])
    period=admin.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s '
                         'AND %s BETWEEN awal AND akhir AND terbuka RETURNING id',(company,DATE)).fetchone()[0]
    try:
        rejected(post,a,closed,uuid4(),allowed=('P0001',))
        assert ledger_snapshot(admin)==before_invalid
    finally:
        admin.execute('UPDATE lajur.periode SET terbuka=true WHERE id=%s',(period,))

    race=uuid4()
    save(a,race,uuid4(),[item(FIRST)])
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda k:racing_post(race,k),(uuid4(),uuid4())))
    assert sum(x is not None for x in results)==1, results
    assert ledger_snapshot(admin)==[x+y for x,y in zip(before_invalid,(1,1,2,1),strict=True)]
    print('PASS one canonical journal, two distinct creditors, per-account reconciliation, date and tenant isolation, guarded replay and atomic reject')

    cat, version, successor = uuid4(),uuid4(),uuid4()
    tax_sql = """SELECT lajur.tambah_versi_pajak(
        %s,%s,'SYN-BIAYA','Uji PPN biaya','beli',%s,%s,NULL,
        'terutang',%s,'umum',1,1,'1291','https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021',
        'Referensi konfigurasi sintetis',%s)"""
    a.execute(tax_sql,(cat,0,version,date(2026,6,1),11,False))
    taxable=uuid4()
    vat_rows=[item(FIRST, jumlah='100000', mode_pajak='belum_termasuk', versi_pajak=str(version),
                   kredit_ppn='masukan'),
              item(fid('pelanggan-a'), akun_kas='1130', jumlah='111000', mode_pajak='termasuk',
                   versi_pajak=str(version), kredit_ppn='beban')]
    assert save(a,taxable,uuid4(),vat_rows)==1
    tax_journal=post(a,taxable,uuid4())
    assert a.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',
        (tax_journal,)).fetchall()==[
        ('1291',1100000,0),('5600',21100000,0),('1110',0,11100000),('1130',0,11100000)]
    def taxes():
        return a.execute(
            """SELECT dasar,ppn,jumlah,akun_pajak,data_pajak->>'id_versi',data_pajak->>'pencatatan'
               FROM lajur.item_dokumen_biaya WHERE dokumen_id=%s ORDER BY urutan""",(taxable,)).fetchall()
    assert taxes()==[(10000000,1100000,11100000,'1291',str(version),'masukan'),
                     (10000000,1100000,11100000,None,str(version),'beban')]
    before_change=taxes()
    starts_after_real_today=date.today()+timedelta(days=30)
    a.execute(tax_sql,(cat,1,successor,starts_after_real_today,10,True))
    stale=uuid4()
    assert save(a,stale,uuid4(),vat_rows,day=starts_after_real_today)==1
    ledger_before_stale=ledger_snapshot(admin)
    rejected(post,a,stale,uuid4(),allowed=('22023',))
    assert taxes()==before_change and ledger_snapshot(admin)==ledger_before_stale
    print('PASS synthetic purchase VAT inclusive/exclusive, explicit expense/input posting, immutable tax version and stale-version rejection')

    # New process config should mount the feature only when all flags are present.
    from importlib import reload
    from unittest.mock import patch
    import os
    import app.main as main_module
    from fastapi.testclient import TestClient
    from kontak_pg import origin
    with patch.dict(os.environ,{'LAJUR_DOKUMEN_BIAYA_ENABLED':'1'}):
        new_app=reload(main_module).app
        smoke=TestClient(new_app,base_url=origin)
        expect(smoke.get('/health'),200)
        expect(smoke.get('/login'),200)
        expect(smoke.get('/biaya/dokumen/baru',follow_redirects=False),401)
        # Migrate session through a fresh login; no credentials from hosted Beta.
        expect(smoke.get('/login'),200)
        signed=submit(smoke,'/login',{'email':'admin-a@contoh.invalid','password':'synthetic-only-login-a-444',
              'csrf':smoke.cookies['lajur_login_csrf']})
        expect(signed,303)
        menu=expect(smoke.get('/biaya'),200)
        assert '/biaya/dokumen/baru' in menu.text and 'Saldo utang per item' in menu.text
        expect(smoke.get('/biaya/baru',follow_redirects=False),303)
        assert 'PPN' in expect(smoke.get(f'/biaya/dokumen/{taxable}'),200).text
        report=expect(smoke.get('/biaya/dokumen/laporan?sampai=2026-06-24'),200)
        assert 'Rp81.000,00' in report.text and 'Rp111.000,00' in report.text
        print('PASS feature-enabled startup, health, protected routes, expense list and published-style report')

        from playwright.sync_api import sync_playwright
        from kontak_pg import host, loopback_web
        with loopback_web() as (port,pin), sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=os.environ['CHROME_BIN'],args=[
                '--no-sandbox','--no-proxy-server',f'--host-resolver-rules=MAP {host} 127.0.0.1:{port}, MAP * ~NOTFOUND',
                '--ignore-certificate-errors-spki-list='+pin])
            for width,height in ((390,844),(1366,900)):
                with browser.new_context(viewport={'width':width,'height':height},service_workers='block') as ctx:
                    page=ctx.new_page()
                    page.goto(origin+'/login')
                    page.get_by_label('Email',exact=True).fill('admin-a@contoh.invalid')
                    page.get_by_label('Kata sandi',exact=True).fill('synthetic-only-login-a-444')
                    page.locator('button[type=submit]').press('Enter')
                    page.wait_for_url(origin+'/draf')
                    page.get_by_role('link',name='Biaya',exact=True).press('Enter')
                    page.get_by_role('link',name='Tambah biaya',exact=True).press('Enter')
                    amount=page.locator('input[name="item[1][jumlah]"]:visible:enabled')
                    amount.fill('100000')
                    page.locator('select[name="item[1][penerima]"]:visible:enabled').select_option(str(FIRST))
                    page.locator('select[name="item[1][akun_kas]"]:visible:enabled').select_option('1110')
                    page.get_by_role('button',name='Salin pilihan item 1').press('Enter')
                    next_amount=page.locator('input[name="item[2][jumlah]"]:visible:enabled')
                    assert next_amount.input_value()==''
                    next_amount.fill('75000')
                    page.locator('select[name="item[2][penerima]"]:visible:enabled').select_option(str(SECOND))
                    page.locator('select[name="item[2][akun_kas]"]:visible:enabled').select_option('1130')
                    page.get_by_role('button',name='Simpan draf',exact=True).press('Enter')
                    page.get_by_role('link',name='Periksa dan posting draf tersimpan').wait_for()
                    assert page.locator('input[name="item[1][jumlah]"]:visible:enabled').input_value()=='100000'
                    assert page.locator('select[name="item[2][akun_kas]"]:visible:enabled').input_value()=='1130'
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            browser.close()
        print('PASS Chromium 390/1366 keyboard, copy without amount, different contacts/banks, save and reopen')
