"""390px SSR/JS parity for VAT treatment correction; mocked HTTP, no financial writes."""
import json,sys
from datetime import date
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));sys.path.insert(0,str(Path(__file__).resolve().parent))
from app import pembelian_web as ui
from test_pembelian_ppn60_web import correction_case
from playwright.sync_api import sync_playwright
OUT=Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-ppn-pembelian-runtime/frontend');OUT.mkdir(exist_ok=True)
root=correction_case();before=root['inverse'];before.update(pemasok=dict(nama='Pemasok Uji'),gudang=dict(kode='G-01',nama='Gudang Satu'))
ident,source,company,key,taxid=[str(uuid4())for _ in range(5)]
v=dict(csrf='fixture',company=company,permintaan=key,sumber=source,fingerprint='f'*64,referensi='FP-UJI',items=[dict(produk='A',satuan='kg',jumlah='100',nilai='1000000',mode_pajak='belum_termasuk',pajak_id=taxid,kredit_ppn='persediaan')])
options=dict(ppn_siap=True,barang=dict(items=[dict(value='A',label='Bahan',base='kg',units=[dict(code='kg',label='kg')])]),pajak=dict(items=[dict(value=taxid,label='PPN Pembelian')]))
original=dict(snapshot=before,nomor='PB-0001',versi=1,tanggal=date(2026,12,7),tanggal_faktur=date(2026,12,7),jatuh_tempo=None,nomor_faktur='F-0001',total=111000000)
with patch.object(ui.gate,'writable',return_value=True):body=ui.editor(ident,v,options,original,mode='ubah',snap=root)
html='<!doctype html><html lang="id"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>*{box-sizing:border-box}body{padding:16px;margin:0;font:16px/1.5 sans-serif}input,select{width:100%;min-height:44px;font:inherit}label,small{display:block}</style><body>'+body+'</body></html>'
posts=[];errors=[]
def route(r):
    if r.request.url.endswith('/pratinjau'):
        posts.append(r.request.post_data);r.fulfill(status=200,content_type='application/json',body=json.dumps(dict(snapshot=root,fingerprint='e'*64,before=True)))
    else:r.fulfill(status=200,content_type='text/html',body=html)
with sync_playwright()as p:
    browser=p.chromium.launch()
    try:
        context=browser.new_context(viewport=dict(width=390,height=900));page=context.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/*',route)
        page.goto('http://127.0.0.1:58764/pembelian/tagihan/'+source+'/ubah')
        ssr=page.locator('[data-correction-metric]').all_inner_texts();assert len(ssr)==3
        assert page.locator('[data-correction-metric=persediaan]').inner_text().replace('\n',' ').endswith('Selisih +Rp 110.000')
        assert 'Selisih −Rp 110.000' in page.locator('[data-correction-metric=masukan]').inner_text()
        assert 'Selisih Rp 0 (tidak berubah)' in page.locator('[data-correction-metric=utang]').inner_text()
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.locator('[data-preview]').click()
        page.wait_for_selector('[data-purchase-correction="1"]')
        js=page.locator('[data-correction-metric]').all_inner_texts()
        assert ssr==js,(ssr,js)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.screenshot(path=str(OUT/'correction-390.png'),full_page=True)
        context.close()
    finally:browser.close()
assert len(posts)==1 and not errors,(len(posts),errors)
result=dict(status='PASS',viewport=390,groups=['SSR3financialDeltas','JSsameValuesAfterPreview','noHorizontalOverflow','legacyNoTaxUnchangedUnit'],ssr=ssr,js=js,preview_requests=len(posts),scope='mock HTTP frontend only; no authenticated PG/hosted/financial writes',errors=errors)
(OUT/'correction-browser-results.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n');print(json.dumps(dict(status='PASS',viewport=390,preview_requests=len(posts),ssr_js_parity=True,errors=errors)))
