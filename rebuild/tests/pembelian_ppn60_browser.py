"""Isolated frontend HTTP mocks, not live/real-DB acceptance. No financial writes."""
import json,sys
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from urllib.parse import parse_qs,urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));sys.path.insert(0,str(Path(__file__).resolve().parent))
from app import pembelian_web as ui
from test_pembelian_ppn60_web import snapshot
from playwright.sync_api import sync_playwright

OUT=Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-ppn-pembelian-runtime/frontend')
OUT.mkdir(exist_ok=True)
pid,warehouse,vendor,taxid,company,key=[str(uuid4())for _ in range(6)]
values=dict(csrf='fixture',company=company,permintaan=key,asal='',fingerprint='',referensi='FP-SINTETIS',pemasok=vendor,gudang=warehouse,tanggal='07-12-2026',tanggal_faktur='07-12-2026',jatuh_tempo='',nomor_faktur='F-0001',akun_utang='2101',items=[dict(produk=pid,satuan='kg',jumlah='100',nilai='1000000',mode_pajak='tanpa_pajak',pajak_id='',kredit_ppn='')])
options=dict(ppn_siap=True,barang=dict(items=[dict(value=pid,label='Bahan uji',base='kg',units=[dict(code='kg',label='kg')])]),gudang=dict(items=[dict(value=warehouse,label='Gudang Satu')]),pemasok=dict(items=[dict(value=vendor,label='Pemasok Uji')]),utang=dict(items=[dict(value='2101',label='2101 · Utang')]),pajak=dict(items=[dict(value=taxid,label='PPN Pembelian')]))
with patch.object(ui.gate,'writable',return_value=True):html=ui.editor(uuid4(),values,options)
html='<!doctype html><html lang="id"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{margin:0;padding:16px;font:16px/1.5 sans-serif}*{box-sizing:border-box}input,select{width:100%;min-height:44px;font:inherit}button,a{min-height:44px}label{display:block}small{display:block}</style><body>'+html+'</body></html>'
posts=[];errors=[]
def route(r):
    url=urlsplit(r.request.url)
    if url.path.endswith('/pratinjau'):
        data=parse_qs(r.request.post_data or '',keep_blank_values=True);posts.append(data)
        s=snapshot()
        if data.get('mode_pajak',['tanpa_pajak'])[0]=='tanpa_pajak':
            s=dict(total=100000000,akun_utang=s['akun_utang'],item=[{k:v for k,v in s['item'][0].items()if k not in('data_pajak','nilai_input','nilai_dasar','ppn','bruto','mode_pajak','kredit_ppn','akun_pajak')}])
        r.fulfill(status=200,content_type='application/json',body=json.dumps(dict(snapshot=s,fingerprint='f'*64,before=False)))
    elif url.path.endswith('/pilihan'):
        r.fulfill(status=200,content_type='application/json',body=json.dumps(dict(items=options['pajak']['items'],page=1,more=False)))
    else:r.fulfill(status=200,content_type='text/html',body=html)

results=[]
with sync_playwright()as p:
    browser=p.chromium.launch()
    try:
        for width in(1440,390):
            context=browser.new_context(viewport=dict(width=width,height=900));page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/*',route)
            page.goto('http://127.0.0.1:58764/pembelian/tagihan/baru');page.wait_for_selector('[data-save]:not([disabled])')
            assert not page.locator('[data-tax-fields]').first.is_visible()
            page.locator('[data-tax-mode]').first.select_option('belum_termasuk')
            assert page.locator('[data-tax-fields]').first.is_visible()
            assert page.locator('select[name=kredit_ppn]').first.input_value()==''
            taxpicker=page.locator('[data-picker][data-kind=pajak]').first
            taxpicker.locator('summary').click();taxpicker.locator('[data-query]').fill('PPN');taxpicker.locator('[data-search]').click()
            page.wait_for_function("document.querySelector('[data-picker][data-kind=pajak] [data-pick-state]').textContent.startsWith('Pilihan dimuat')")
            assert taxpicker.locator('select option').first.text_content()=='Pilih pajak pembelian'
            taxpicker.locator('select').select_option(taxid);page.locator('select[name=kredit_ppn]').first.select_option('masukan')
            page.wait_for_function("document.querySelector('[data-impact]').textContent.includes('Ringkasan PPN')")
            impact=page.locator('[data-impact]').inner_text()
            for val in('Rp 1.272.000','Rp 1.382.000','Rp 110.000'):assert val in impact
            page.screenshot(path=str(OUT/f'frontend-{width}.png'),full_page=True)
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), 'horizontal overflow'
            page.locator('[data-tax-mode]').first.select_option('tanpa_pajak')
            assert page.locator('select[name=pajak_id]').first.input_value()==''
            assert page.locator('select[name=kredit_ppn]').first.input_value()==''
            page.wait_for_function("!document.querySelector('[data-impact]').textContent.includes('Ringkasan PPN')")
            results.append(dict(width=width,passed=['optionalVAT','explicitTreatment','taxSearchLabel','canonicalPreviewSeparateValues','noHorizontalOverflow','removeVATClearsFields']))
            context.close()
    finally:browser.close()
assert not errors,errors
(OUT/'browser-results.json').write_text(json.dumps(dict(status='PASS',scope='frontend mocks only; no DB/auth/financial write',results=results,preview_requests=len(posts),errors=errors),indent=2)+'\n')
print(json.dumps(dict(status='PASS',viewports=[1440,390],groups=12,preview_requests=len(posts),errors=errors)))
