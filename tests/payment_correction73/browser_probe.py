import json
from browser_runtime import Browser
from client import Client,ROOT
c=Client();assert c.manifest['database']=='uji_lajur_payment73_b2e300d9ed14_v4'
with Browser('BROWSER-v4-PROBE',1366) as b:
 b.login();b.goto('/pembelian/tagihan/1cc395de-9450-4897-96cc-59374af33ec0');b.page.screenshot(path=str(b.out/'invoice.png'),full_page=True)
 text=b.page.locator('main').inner_text();(b.out/'invoice.txt').write_text(text)
 print(text[-18000:]);print(json.dumps(b.page.locator('a').evaluate_all('(els)=>els.map(a=>({text:a.innerText,url:a.getAttribute("href")})).filter(a=>/Ubah|Hapus|pembayaran/i.test(a.text))'),ensure_ascii=False))
 b.rep['status']='PASS_READONLY_NATIVE_INVOICE_PROBE';b.save()
