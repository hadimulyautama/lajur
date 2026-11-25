"""Review-to-post contract through real catalogues, canonical ledger and staff browser."""
from datetime import date
from importlib import reload
import os
import time
from urllib.parse import urlsplit
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright, expect as browser_expect
from psycopg.types.json import Jsonb
from app import dokumen_biaya_preview as review
from biaya_terutang_pg import fid, limited, settings
from kontak_pg import base, ledger_snapshot, real
from produk_pg import expect, submit
from test_dokumen_biaya import item
from test_pajak_stream import Markup
import app.main as main
import kontak_pg

DAY=date(2026,7,12)
with settings(),patch.dict(os.environ,{'LAJUR_DOKUMEN_BIAYA_ENABLED':'1','LAJUR_KOREKSI_ITEM_ENABLED':'1',
        'LAJUR_FAKTUR_JASA_ENABLED':'1','LAJUR_PPN_FAKTUR_JASA_ENABLED':'1'}), \
        real(**base,autocommit=True) as admin,limited('a') as a,limited('b') as b:
    assert admin.execute("SELECT current_setting('server_version_num')").fetchone()==('180007',)
    tax,version=uuid4(),uuid4()
    a.execute("""SELECT lajur.tambah_versi_pajak(%s,0,%s,'Uji tinjau biaya','beli',%s,
        %s,NULL,'terutang',11,'umum',1,1,'1291',
        'https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021','Konfigurasi sintetis',false)""",
        (tax,'SYN-REVIEW-'+tax.hex[:8].upper(),version,date(2026,7,1)))
    rows=[item(fid('pemasok-a'),jumlah='100000',mode_pajak='belum_termasuk',
                versi_pajak=str(version),kredit_ppn='masukan',tag=['angsuran']),
          item(fid('pemasok-a'),jumlah='111000',mode_pajak='termasuk',
               versi_pajak=str(version),kredit_ppn='beban',mode_bayar='terutang',
               akun_kas='',jatuh_tempo='2026-07-20',tag=['pemeliharaan'])]
    expected=[('1291',1100000,0),('5600',21100000,0),('1110',0,11100000),('2100',0,11100000)]
    app=reload(main).app
    client=TestClient(app,base_url=kontak_pg.origin)
    expect(client.get('/login'),200)
    expect(submit(client,'/login',dict(email='admin-a@contoh.invalid',password='synthetic-only-login-a-444',
        csrf=client.cookies['lajur_login_csrf'])),303)
    def draft():
        ident=uuid4()
        a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'REVIEW-REF',%s)",
                  (ident,uuid4(),DAY,Jsonb(rows)))
        return ident
    doc=draft()
    values=dict(nomor='REVIEW',tanggal=DAY.isoformat(),referensi='REVIEW-REF',items=rows)
    before=ledger_snapshot(admin)
    result,labels=review.hitung(a,values)
    assert (result.total,result.dibayar,result.terutang)==(22200000,11100000,11100000)
    assert [(r.akun,r.debit,r.kredit) for r in result.jurnal]==expected
    assert ledger_snapshot(admin)==before
    html=expect(client.get(f'/biaya/dokumen/{doc}/posting'),200).text
    assert 'Total bruto' in html and 'Rp222.000,00' in html and 'Utang baru' in html and 'REVIEW-REF' in html
    assert 'Rencana jurnal dalam rupiah' in html and 'PPN Masukan Rp11.000,00' in html
    assert ledger_snapshot(admin)==before
    form={name:Markup(html).find('input',name=name,type='hidden')[0]['value']
          for name in ('csrf','company','request_key','revisi')}
    expect(submit(client,f'/biaya/dokumen/{doc}/posting',form),303)
    journal=a.execute('SELECT jurnal_id FROM lajur.posting_dokumen_biaya WHERE id=%s',(doc,)).fetchone()[0]
    assert a.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(journal,)).fetchall()==expected
    expect(submit(client,f'/biaya/dokumen/{doc}/posting',form),303)
    posted=expect(client.get(f'/biaya/dokumen/{doc}'),200).text
    assert all(value in posted for value in ('REVIEW-REF','angsuran','pemeliharaan','5600','Tarif tersimpan','11%','Total Rp222.000,00'))
    assert b.execute('SELECT id FROM lajur.draf_dokumen_biaya WHERE id=%s',(doc,)).fetchone() is None
    print('PASS actual review matches canonical posting, same tax version two treatments, preview read-only, replay and complete snapshot readback')

    # Staff navigation and explicit posting on both viewports; no disabled editor copied into confirmation.
    with patch.object(kontak_pg,'app',app),kontak_pg.loopback_web() as (port,pin),sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.environ['CHROME_BIN'],args=[
            '--no-sandbox','--no-proxy-server',f'--host-resolver-rules=MAP {kontak_pg.host} 127.0.0.1:{port}, MAP * ~NOTFOUND',
            '--ignore-certificate-errors-spki-list='+pin])
        for width,height in ((390,844),(1366,900)):
            ident=draft()
            number=a.execute('SELECT nomor FROM lajur.draf_dokumen_biaya WHERE id=%s',(ident,)).fetchone()[0]
            before=ledger_snapshot(admin)
            with browser.new_context(viewport={'width':width,'height':height},service_workers='block') as context:
                page=context.new_page()
                trace=[];started=time.monotonic()
                def is_post(request):
                    return request.method=='POST' and request.url.endswith('/posting')
                def event(kind,request,detail=None):
                    if is_post(request):
                        trace.append(dict(event=kind,path=urlsplit(request.url).path,
                                          ms=round((time.monotonic()-started)*1000),detail=detail))
                page.on('request',lambda request:event('request',request))
                page.on('requestfailed',lambda request:event('requestfailed',request,request.failure))
                page.on('response',lambda response:event('response',response.request,response.status))
                def follow(locator):
                    with page.expect_navigation(wait_until='load'):
                        locator.press('Enter')
                try:
                    page.goto(kontak_pg.origin+'/login')
                    page.get_by_label('Email',exact=True).fill('admin-a@contoh.invalid')
                    page.get_by_label('Kata sandi',exact=True).fill('synthetic-only-login-a-444')
                    page.get_by_role('button',name='Masuk ke Lajur',exact=True).press('Enter')
                    page.wait_for_url(kontak_pg.origin+'/draf')
                    follow(page.get_by_role('link',name='Biaya',exact=True))
                    follow(page.get_by_role('link',name=number,exact=True))
                    follow(page.get_by_role('link',name='Periksa dan posting draf tersimpan',exact=True))
                    page.get_by_role('heading',name='Ringkasan dampak Biaya',exact=True).wait_for(state='visible')
                    page.locator('#loading-state').wait_for(state='hidden')
                    assert page.get_by_text('Rp222.000,00',exact=True).count()>=1
                    assert page.get_by_role('button',name='Tambah item',exact=True).count()==0
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    follow(page.get_by_role('link',name='Batal',exact=True))
                    page.get_by_role('heading',name='Biaya',exact=True).wait_for()
                    assert ledger_snapshot(admin)==before
                    follow(page.get_by_role('link',name=number,exact=True))
                    follow(page.get_by_role('link',name='Periksa dan posting draf tersimpan',exact=True))
                    page.locator('#loading-state').wait_for(state='hidden')
                    post_button=page.get_by_role('button',name='Posting draf Biaya',exact=True)
                    browser_expect(post_button).to_be_enabled()
                    ready=post_button.evaluate("e=>({disabled:e.disabled,scaffold:!!e.closest('#page-scaffold'),action:e.form?.getAttribute('action'),state:document.readyState})")
                    assert ready==dict(disabled=False,scaffold=False,action=f'/biaya/dokumen/{ident}/posting',state='complete'),ready
                    with page.expect_navigation(wait_until='load'):
                        with page.expect_response(lambda r: r.request.method=='POST' and r.url.endswith('/posting')) as posted_response:
                            post_button.press('Enter')
                    assert posted_response.value.status==303, page.locator('main').inner_text()
                    assert [x['event'] for x in trace]==['request','response'],trace
                    assert trace[-1]['detail']==303,trace
                    print('Synthetic review POST verified',width,ready,trace,flush=True)
                    assert ledger_snapshot(admin)==[n+d for n,d in zip(before,(1,1,4,1),strict=True)]
                    actual=a.execute('SELECT jurnal_id FROM lajur.posting_dokumen_biaya WHERE id=%s',(ident,)).fetchone()[0]
                    assert a.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(actual,)).fetchall()==expected
                    page.get_by_text('Total Rp222.000,00',exact=False).wait_for()
                    assert page.get_by_text('Referensi: REVIEW-REF',exact=True).is_visible()
                    assert page.get_by_role('link',name='Kembali ke Biaya',exact=True).is_visible()
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
                except Exception:
                    current=page.locator('main') if page.locator('main').count() else page.locator('body')
                    print('Synthetic review browser failure',width,page.url,'POST trace',trace,'readyState',page.evaluate('document.readyState'),current.inner_text(),flush=True)
                    raise
        browser.close()
    print('PASS review, cancel without posting, explicit post and snapshot detail in Chromium 390/1366')
