"""Independent UI QA: native invoice -> actual HTTPS/FastAPI/Rust/PG.
Only allocated synthetic B; one submission per intent, ACK persisted first.
"""
import json,re,traceback
from urllib.parse import urlsplit
from playwright.sync_api import expect
from browser_runtime import Browser,ORIGIN
from client import Client,ROOT
c=Client();F=ROOT/'docs/qa/payment_correction73';out=F/'BROWSER-v4-FINAL-R3.json';assert not out.exists(),'Read receipt before any repeat'
assert c.manifest['database']=='uji_lajur_payment73_b2e300d9ed14_v4'
PIN='b2e300d9ed14e26147b02bff8231fc5073c444a301b02aa7a46699b31c6b04cf';assert c.sql('SELECT to_jsonb(lajur.registri_koreksi_pembayaran73());')==PIN
B='853b9721-1aee-417b-b7c0-a172a3d7fefc';INV='1cc395de-9450-4897-96cc-59374af33ec0';PATH='/pembelian/tagihan/'+INV
r=dict(status='INTENT_BROWSER_FINAL',pin=PIN,database=c.manifest['database'],payment=B,steps=[],limits=['Chromium only; Safari/WebKit not tested','Isolated actual HTTPS fixture, not hosted Beta','QA Rust opt0 binary; production release build pending'],beta_touched=False,full_ci=False)
def save():out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n')
def snap(who='a'):
 return c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'payments',(SELECT count(*)FROM lajur.pembayaran_pembelian),'lines',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'cash_ap',(SELECT jsonb_object_agg(z.akun,z.saldo::text)FROM(SELECT akun,sum(debit::numeric-kredit::numeric)saldo FROM lajur.baris_jurnal WHERE akun IN('1110','1120','1130','2100')GROUP BY akun)z));",who)
def invoice():return next(x for x in c.read('invoices',supplier_id=r['initial_detail']['input']['supplier_id'],per_page=100)['items']if x['source']['document_id']==INV)
def step(name,**kw):v=dict(name=name,**kw);r['steps'].append(v);save();return v
def screen(b,name):
 b.page.screenshot(path=str(b.out/(name+'.png')),full_page=True)
 body=b.page.locator('main').inner_text();(b.out/(name+'.txt')).write_text(body)
 g=b.page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth,body:document.body.scrollWidth})');e=step(name,width=b.width,geometry=g,text=body);assert g['scroll']<=g['width']+1,g
 return e
def open_action(b,action):
 b.goto(PATH);p=b.page;a=p.locator('a[href*="'+B+'/'+action+'"]');expect(a).to_have_count(1);a.click();expect(p.get_by_role('heading',name=('Ubah'if action=='ubah'else'Hapus')+' pembayaran tagihan',exact=True)).to_be_visible();return p

def prepare(b,amount=None,deleting=False):
 p=b.page
 if not deleting:
  expect(p.get_by_label('Tanggal asal',exact=True)).to_have_attribute('readonly','')
  expect(p.get_by_role('combobox',name='Pemasok',exact=True)).to_have_count(0)
  expect(p.get_by_role('combobox',name='Tambahkan tagihan',exact=True)).to_have_count(0)
  a=p.get_by_label(re.compile('^Jumlah untuk '));expect(a).to_have_count(1);a.fill(amount)
  a.focus();p.keyboard.press('Tab');step('keyboard_tab_moves',width=b.width,moved=p.evaluate('document.activeElement?.outerHTML'));assert not a.evaluate('(e)=>e===document.activeElement')
 p.get_by_label('Alasan hapus'if deleting else'Alasan koreksi',exact=True).fill('QA browser fixture '+('hapus'if deleting else amount))
 button=p.get_by_role('button',name='Hapus'if deleting else'Simpan Perubahan',exact=True);expect(button).to_be_enabled(timeout=30000)
 expect(p.get_by_role('region',name='Dampak sebelum Simpan')).to_be_visible() if p.get_by_role('region',name='Dampak sebelum Simpan').count() else expect(p.get_by_text('Dampak sebelum Simpan',exact=True)).to_be_visible()
 return button

def submit(b,name,button,expected_revision):
 p=b.page;e=step(name,status='INTENT_ONE_UI_SUBMISSION',before=snap(),before_detail=c.read('detail',id=B),before_invoice=invoice())
 with p.expect_response(lambda x:x.request.method=='POST'and urlsplit(x.url).path=='/api/v1/purchasing/supplier-money/commands',timeout=45000)as response:button.click()
 resp=response.value
 records=[json.loads(line)for line in (b.out/'rpc.jsonl').read_text().splitlines()]
 actual=next(x for x in reversed(records)if x.get('phase')=='HTTP_OBSERVED'and x.get('method')=='POST'and x['path']=='/api/v1/purchasing/supplier-money/commands')
 e.update(status='HTTP_ACK_OBSERVED_NOT_YET_ASSERTED',http_status=actual['status'],command=actual['request_body'],ack=actual['response']);save()
 assert actual['status']==201,e
 ack=e['ack'];assert ack['document_id']==B and ack['revision']==expected_revision and ack['replayed']is False,ack
 p.wait_for_url(re.compile(re.escape(ORIGIN+PATH)+r'\?bayar_page=1&per_page=50#riwayat-pembayaran'),timeout=30000)
 expect(p.locator('#riwayat-pembayaran')).to_be_visible();e.update(after=snap(),after_detail=c.read('detail',id=B),after_invoice=invoice(),return_url=p.url)
 assert e['command']['document_id']==B and e['command']['kind']=='single_payment'
 if e['command']['action']=='update':
  assert e['command']['input']['date']==r['initial_detail']['input']['date']and e['command']['input']['supplier_id']==r['initial_detail']['input']['supplier_id']
  assert e['command']['input']['allocations'][0]['source']==r['initial_detail']['input']['allocations'][0]['source']
 assert e['after']['stock']==e['before']['stock'];e['status']='PASS_ACK_RETURN_AND_READBACK';save();return e
try:
 old=json.loads((F/'BROWSER-v4-FINAL-R2.json').read_text());r.update({k:old[k]for k in ['initial','initial_detail','other_tenant','initial_invoice']});r['prior_receipt']='BROWSER-v4-FINAL-R2.json';save()
 records=[json.loads(line)for line in (F/'browser/BROWSER-v4-DESKTOP-R2/rpc.jsonl').read_text().splitlines()]
 ack=next(x for x in records if x.get('phase')=='HTTP_OBSERVED'and x.get('method')=='POST'and x['path']=='/api/v1/purchasing/supplier-money/commands');step('recover_desktop_ack_no_retry',ack=ack,after=snap(),detail=c.read('detail',id=B),invoice=invoice())
 assert ack['status']==201 and ack['response']['revision']==2 and c.read('detail',id=B)['input']['amount_minor']=='90000' and invoice()['remaining_minor']=='2910000'
 with Browser('BROWSER-v4-DESKTOP-READBACK-R3',1366)as b:
  b.login();b.goto(PATH+'?bayar_page=1&per_page=50#riwayat-pembayaran');expect(b.page.locator('#riwayat-pembayaran')).to_be_visible();screen(b,'desktop-post-ack-readback');b.rep['status']='PASS_DESKTOP_READBACK_NO_POST';b.save()
 with Browser('BROWSER-v4-MOBILE-R3',390)as b:
  b.login();open_action(b,'ubah');button=prepare(b,'800');screen(b,'mobile-update-preview');e=submit(b,'mobile_correct_90000_to_80000',button,3)
  assert e['after']['journals']==e['before']['journals']+2 and e['after_invoice']['remaining_minor']=='2920000';screen(b,'mobile-after-correction')
  open_action(b,'hapus');button=prepare(b,deleting=True);screen(b,'mobile-delete-preview');e=submit(b,'mobile_delete_80000',button,4)
  assert e['after']['journals']==e['before']['journals']+1 and e['after_detail']['summary']['status']=='deleted'and e['after_invoice']['remaining_minor']=='3000000';screen(b,'mobile-after-delete');b.rep['status']='PASS_MOBILE_CORRECTION_DELETE_RETURN';b.save()
 r.update(final=snap(),final_detail=c.read('detail',id=B),final_history=c.read('history',id=B),final_invoice=invoice(),final_other_tenant=snap('b'));save()
 assert r['final']['journals']==r['initial']['journals']+5 and r['final']['stock']==r['initial']['stock'] and r['final_other_tenant']==r['other_tenant']
 assert int(r['final']['cash_ap']['1120'])-int(r['initial']['cash_ap']['1120'])==100000
 assert int(r['final']['cash_ap']['2100'])-int(r['initial']['cash_ap']['2100'])==-100000
 assert all(r['final']['cash_ap'][a]==r['initial']['cash_ap'][a]for a in ['1110','1130'])
 for name in ['BROWSER-v4-DESKTOP-READBACK-R3','BROWSER-v4-MOBILE-R3']:
  rep=json.loads((F/'browser'/name/'receipt.json').read_text());assert not any(rep[k]for k in ['page_errors','external_requests','websockets','blocked_requests','proxy_errors'])
 r['status']='PASS_INDEPENDENT_BROWSER_DESKTOP_MOBILE_CANCEL_TWO_CORRECTIONS_DELETE';save();print(r['status'])
except BaseException as error:
 r.update(status='STOP_RECONCILE_BROWSER_FINAL',error=str(error),traceback=traceback.format_exc());save()
 try:r.update(observed=snap(),observed_detail=c.read('detail',id=B),observed_invoice=invoice());save()
 except BaseException as e:r['readback_error']=str(e);save()
 raise
