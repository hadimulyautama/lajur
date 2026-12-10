"""Read-only financial delta on the default production Rust binary.
Browser preview POST is nonposting; Cancel, no commands endpoint invocation.
"""
import json,re
from urllib.parse import urlsplit
from playwright.sync_api import expect
from browser_runtime import Browser,ORIGIN
from client import Client,ROOT
c=Client();F=ROOT/'docs/qa/payment_correction73';out=F/'BROWSER-PRODUCTION-DELTA-R2.json';assert not out.exists()
PIN='b2e300d9ed14e26147b02bff8231fc5073c444a301b02aa7a46699b31c6b04cf';BIN='76cd977c60977a91966c281cf63aa03b1c7bf8b69b2267314dfeb10415b3a244';A='ddbbb5c5-14bb-4ad8-9321-cee12185c4e2';B='853b9721-1aee-417b-b7c0-a172a3d7fefc';PATH='/pembelian/tagihan/1cc395de-9450-4897-96cc-59374af33ec0'
pointer=json.loads((F/'HTTP-RUNTIME73-CURRENT.json').read_text());assert pointer['binary_sha256']==BIN and pointer['receipt']=='HTTP-RUNTIME73-PRODUCTION-START.json'
r=dict(status='INTENT_PRODUCTION_BINARY_READONLY_UI_DELTA',database=c.manifest['database'],binary=BIN,pin=PIN,cases=[],limits=['Chromium only; Safari/WebKit not tested','Isolated production-binary fixture, not hosted Beta'],beta_touched=False,full_ci=False)
def save():out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n')
try:
 r.update(before=c.image(),detail_a=c.read('detail',id=A),detail_b=c.read('detail',id=B));save();assert r['detail_a']['summary']['revision']==2 and r['detail_a']['input']['amount_minor']=='250000'and r['detail_a']['input']['cash_account']=='1110';assert r['detail_b']['summary']['revision']==4 and r['detail_b']['summary']['status']=='deleted'
 for width in [1366,390]:
  with Browser('BROWSER-PRODUCTION-DELTA-R2-'+str(width),width)as b:
   p=b.page;b.login();b.goto(PATH);p.locator('a[href*="'+A+'/ubah"]').click();expect(p.get_by_role('heading',name='Ubah pembayaran tagihan',exact=True)).to_be_visible()
   expect(p.get_by_label('Tanggal asal',exact=True)).to_have_attribute('readonly','');expect(p.get_by_label(re.compile('^Jumlah untuk '))).to_have_value('2500,00')
   p.get_by_label('Referensi',exact=True).fill('QA production preview only '+str(width));p.get_by_label('Alasan koreksi',exact=True).fill('QA Batal production binary '+str(width));expect(p.get_by_role('button',name='Simpan Perubahan',exact=True)).to_be_enabled(timeout=30000)
   calls=[json.loads(x)for x in (b.out/'rpc.jsonl').read_text().splitlines()];pv=next(x for x in reversed(calls)if x['method']=='POST'and x['path']=='/api/v1/purchasing/supplier-money/preview'and x['phase']=='HTTP_OBSERVED')
   e=dict(width=width,status='PREVIEW_ACK_OBSERVED_BEFORE_ASSERT',preview=pv,before=c.image(),url=p.url);r['cases'].append(e);save();v=pv['response'];cmd=pv['request_body'];assert pv['status']==200 and v['kind']=='single_payment'and v['action']=='update'and v['amount_minor']=='250000'and v['cash_change_minor']=='0'
   assert cmd['revision']==2 and cmd['document_id']==A and cmd['input']['cash_account']=='1110'and cmd['input']['date']==r['detail_a']['input']['date']and cmd['input']['supplier_id']==r['detail_a']['input']['supplier_id']and cmd['input']['allocations']==r['detail_a']['input']['allocations']
   assert len(v['invoice_effects'])==1 and v['invoice_effects'][0]['source']==cmd['input']['allocations'][0]['source']and v['invoice_effects'][0]['before_minor']==v['invoice_effects'][0]['after_minor']=='3000000'
   assert v['invoice_effects'][0]['applied_before_minor']==v['invoice_effects'][0]['applied_after_minor']=='250000'
   e['geometry']=p.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth,body:document.body.scrollWidth})');assert e['geometry']['scroll']<=width+1
   p.screenshot(path=str(b.out/'preview.png'),full_page=True);(b.out/'preview.txt').write_text(p.locator('main').inner_text())
   e['intent']='Batal only; no Save command';save();p.on('dialog',lambda d:d.accept());p.get_by_role('button',name='Batal',exact=True).click();p.wait_for_url(re.compile(re.escape(ORIGIN+PATH)+r'\?bayar_page=1&per_page=50#riwayat-pembayaran'));expect(p.locator('#riwayat-pembayaran')).to_be_visible()
   e.update(after=c.image(),return_url=p.url);save();assert e['before']==e['after']==r['before'];p.screenshot(path=str(b.out/'return.png'),full_page=True)
   calls=[json.loads(x)for x in (b.out/'rpc.jsonl').read_text().splitlines()];assert not any(x['method']=='POST'and x['path'].endswith('/commands')for x in calls)
   e['status']='PASS_PREVIEW_FIXED_SOURCE_NO_NET_FINANCIAL_CHANGE_CANCEL_RETURN';b.rep['status']='PASS_PRODUCTION_BINARY_READONLY_DELTA';b.save();save()
  rep=json.loads((b.out/'receipt.json').read_text());e['transport']={k:rep[k]for k in ['page_errors','proxy_errors','external_requests','blocked_requests','websockets','fixture_certificate_trust','all_owned_browser_resources_closed']};save();assert all(not rep[k]for k in ['page_errors','proxy_errors','external_requests','blocked_requests','websockets'])and rep['all_owned_browser_resources_closed']
 r.update(after=c.image(),final_a=c.read('detail',id=A),final_b=c.read('detail',id=B));save();assert r['after']==r['before']and r['final_a']==r['detail_a']and r['final_b']==r['detail_b'];assert c.sql('SELECT to_jsonb(lajur.registri_koreksi_pembayaran73());')==PIN
 r['status']='PASS_PRODUCTION_BINARY_1366_390_PREVIEW_CANCEL_ZERO_PROXY_ERRORS';save();print(r['status'])
except BaseException as e:
 r.update(status='STOP_PRODUCTION_DELTA_RECONCILE',error=str(e));save()
 try:r['observed_after']=c.image();save()
 except BaseException as re:r['readback_error']=str(re);save()
 raise
