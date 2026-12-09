"""Explicit phases; existing result directories prohibit accidental replay."""
from runtime86 import *

INTENT=json.loads((W/'docs/qa/dp-pembelian86/RECOVERY70-INTENT.json').read_text())
IDS=INTENT['manifest']['ids']
ORDER=IDS['order'];DP=IDS['dp']

def ledger_snapshot(r,label):
 code=r'''import json,sys
from pathlib import Path
sys.path.insert(0,'/tmp/qa-deps')
import psycopg
a=json.loads(Path('/tmp/lajur-native68/runtime/auth.private.json').read_text())
with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='lajur_dp70_runtime_final',user='lajur_pilot_a',password=a['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem')as c:
 assert c.pgconn.ssl_in_use
 journals=dict(c.execute("SELECT j.id::text,md5(jsonb_build_object('header',to_jsonb(j),'lines',(SELECT jsonb_agg(to_jsonb(b)ORDER BY b.urutan)FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)))::text)FROM lajur.jurnal j").fetchall())
 bad=c.execute('SELECT count(*)FROM(SELECT jurnal_id FROM lajur.baris_jurnal GROUP BY jurnal_id HAVING sum(debit::numeric-kredit::numeric)<>0)s').fetchone()[0]
 balances=dict(c.execute("SELECT akun,sum(debit::numeric-kredit::numeric)::text FROM lajur.baris_jurnal WHERE akun=ANY(%s)GROUP BY akun",(['P86_AP','P86_DP','P86_GRNI','P86_INV','1110'],)).fetchall())
 c.rollback()
print(json.dumps(dict(journals=journals,unbalanced=bad,balances=balances)))
'''
 result=subprocess.run(D+['exec','-i',CID,'python','-B','-c',code],capture_output=True,text=True,timeout=20);need(result.returncode==0,'Read-only ledger snapshot failed')
 v=json.loads(result.stdout);need(v['unbalanced']==0,'Unbalanced canonical journal');r.event('LEDGER_SNAPSHOT',label=label,data=v);return v

def unchanged_original_journals(before,after):
 need(all(after['journals'].get(k)==v for k,v in before['journals'].items()),'An existing canonical journal was overwritten')

def read(r,suffix):
 company={'a':'831c5c06-9595-4019-b496-bf1d363050a6','b':'e8a9c4cc-20cb-4bf4-b88d-1e5abed33884'}[r.who]
 result=r.page.evaluate('async q=>{const r=await fetch(q.path,{credentials:"same-origin",cache:"no-store",headers:{Accept:"application/json","X-Lajur-Company":q.company}});return {status:r.status,data:await r.json()}}',dict(path=API+suffix,company=company))
 r.event('READ_API',path=suffix,result=result);need(result['status']==200,'Read API failed');return result['data']

def choose(r,label,term,keyboard=False):
 box=r.page.get_by_role('combobox',name=label,exact=False);box.fill(term)
 options=r.page.get_by_role('option').filter(has_text=term);expect(options.first).to_be_visible()
 if keyboard:box.press('ArrowDown');box.press('Enter')
 else:options.first.click()

def save(r,label,case,double=False):
 button=r.page.get_by_role('button',name=label,exact=True);expect(button).to_be_enabled(timeout=30000)
 r.event('INTENT_FINANCIAL_POST',case=case,impact=r.page.locator('.receiving-impact').inner_text())
 before=len([x for x in r.rep['rpc']if x['method']=='POST'and x['path']==API+'/commands'])
 with r.page.expect_response(lambda x:x.request.method=='POST'and x.url==ORIGIN+API+'/commands')as response:
  button.dblclick()if double else button.click()
 ack=response.value.json();r.event('POST_RECEIPT',case=case,status=response.value.status,ack=ack)
 need(response.value.status in (200,201),'Financial POST failed; reconcile before retry')
 expect(r.page).to_have_url(ORIGIN+PREFIX+'/dp/dokumen/'+ack['document_id'])
 r.page.get_by_role('heading',name='Riwayat perubahan & jurnal',exact=True).wait_for()
 after=len([x for x in r.rep['rpc']if x['method']=='POST'and x['path']==API+'/commands'])
 need(after-before==1,'Duplicate browser command dispatch');return ack

def probe(width,who='a'):
 with Runtime('probe-'+str(width)+'-'+who,width,who)as r:
  r.login();r.goto(PREFIX+'/dp/pesanan/'+ORDER)
  if who=='b':
   expect(r.page.get_by_role('alert').first).to_be_visible();r.screenshot('cross-company-denied');r.rep['status']='PASS_READ_ONLY_TENANT_DENIAL';return
  r.page.get_by_role('heading',name=re.compile(r'^DP & alokasi')).wait_for();r.screenshot('order-list')
  r.page.locator('.transaction-list').wait_for();r.screenshot('order-list-loaded')
  r.goto(PREFIX+'/dp/dokumen/'+DP);r.page.get_by_role('heading',name='Riwayat perubahan & jurnal',exact=True).wait_for()
  r.page.locator('.receiving-history').wait_for()
  expect(r.page.get_by_text('Rekening pembayaran',exact=True)).to_be_visible();expect(r.page.get_by_text('Akun uang muka pemasok',exact=True)).to_be_visible();r.screenshot('advance-detail')
  r.page.get_by_role('link',name='Alokasikan DP',exact=True).click();expect(r.page).to_have_url(re.compile('advance='+DP))
  box=r.page.get_by_role('combobox',name='DP sumber',exact=False)
  expect(box).not_to_have_value('');expect(r.page.get_by_text(re.compile('Sisa DP pilihan:'))).not_to_contain_text('Rp0,00')
  r.screenshot('allocation-preset')
  if width==390:
   setup=json.loads((OUT/'SETUP-INVOICE.json').read_text());invoice=setup['invoice']['ack'];before=read(r,'/orders/'+ORDER)
   choose(r,'Tagihan tujuan',invoice['number'],keyboard=True);r.page.get_by_label('Tanggal',exact=True).fill('2026-12-02');r.page.get_by_label('Jumlah (Rp)',exact=True).fill('10000000')
   expect(r.page.get_by_role('button',name='Simpan Alokasi',exact=True)).to_be_enabled();r.screenshot('allocation-impact-ready')
   r.page.once('dialog',lambda d:d.accept());r.page.get_by_role('button',name='Batal',exact=True).click();after=read(r,'/orders/'+ORDER);need(after==before,'Batal mutated order facts');r.event('FILLED_ALLOCATION_CANCEL_NO_MUTATION_PASS')
   r.page.locator('.transaction-list').wait_for();r.page.get_by_label('Cari nomor atau pemasok',exact=True).fill('NO-MATCH-QA86');r.page.get_by_role('button',name='Cari',exact=True).click()
   expect(r.page.locator('.receiving-empty')).to_be_visible();r.screenshot('empty-filter')
   r.page.get_by_label('Cari nomor atau pemasok',exact=True).fill('');r.page.get_by_role('button',name='Cari',exact=True).click();r.page.locator('[data-transaction-id]').first.wait_for();r.screenshot('loaded-mobile-cards')
  else:r.page.get_by_role('button',name='Batal',exact=True).click()
  r.rep['status']='PASS_READ_ONLY_DETAIL_PRESET_CANCEL'

def advance_crud(width):
 with Runtime('advance-crud-'+str(width),width)as r:
  r.login();r.goto(PREFIX+'/dp/pesanan/'+ORDER);r.page.get_by_role('heading',name=re.compile(r'^DP & alokasi')).wait_for()
  before=read(r,'/orders/'+ORDER);r.page.get_by_role('link',name=re.compile(r'Catat DP$')).click()
  r.page.get_by_label('Tanggal',exact=True).fill('2026-12-01');r.page.get_by_label('Jumlah (Rp)',exact=True).fill('1500000')
  choose(r,'Rekening pembayaran','1110',keyboard=True);choose(r,'Akun uang muka pemasok','P86_DP')
  r.page.get_by_label('Referensi',exact=True).fill('Pembayaran pemasok QA86 '+str(width))
  expect(r.page.get_by_role('button',name='Simpan DP',exact=True)).to_be_enabled();r.screenshot('create-preview')
  # Cancel first is intentionally a no-write path. A later form is newly entered.
  r.page.once('dialog',lambda d:d.accept());r.page.get_by_role('button',name='Batal',exact=True).click()
  after=read(r,'/orders/'+ORDER);need(after==before,'Batal changed canonical order facts');r.event('BATAL_NO_MUTATION_PASS')
  r.page.get_by_role('link',name=re.compile(r'Catat DP$')).click()
  r.page.get_by_label('Tanggal',exact=True).fill('2026-12-01');r.page.get_by_label('Jumlah (Rp)',exact=True).fill('1500000')
  choose(r,'Rekening pembayaran','1110',keyboard=True);choose(r,'Akun uang muka pemasok','P86_DP')
  r.page.get_by_label('Referensi',exact=True).fill('Pembayaran pemasok QA86 '+str(width));ack=save(r,'Simpan DP','create-own-DP',double=True)
  r.screenshot('created-detail');r.page.get_by_role('link',name='Ubah',exact=True).click()
  r.page.get_by_label('Jumlah (Rp)',exact=True).fill('1750000');r.page.get_by_label('Alasan koreksi',exact=False).fill('Koreksi nominal data uji')
  ack2=save(r,'Simpan DP','update-own-DP');need(ack2['document_id']==ack['document_id'],'Update changed document identity');r.screenshot('updated-detail')
  r.page.get_by_role('link',name='Hapus',exact=True).click();r.page.get_by_label('Alasan hapus',exact=False).fill('Transaksi contoh dibatalkan')
  save(r,'Hapus','delete-own-DP');r.screenshot('deleted-detail');final=read(r,'/orders/'+ORDER)
  need(final['advance_remaining_minor']==before['advance_remaining_minor']and final['payable_remaining_minor']==before['payable_remaining_minor'],'Create/update/delete did not restore balances')
  need(not r.rep['page_errors'],'Browser page error');r.rep['status']='PASS_BROWSER_ADVANCE_CRUD_CANCEL_DOUBLECLICK'

def allocation_crud(width):
 setup=json.loads((OUT/'SETUP-INVOICE.json').read_text());need(setup['status']=='PASS_SINGLE_RECEIPT_INVOICE','Invoice setup not confirmed')
 invoice=setup['invoice']['ack'];invoice_number=invoice['number']
 with Runtime('allocation-crud-'+str(width),width)as r:
  r.login();r.goto(PREFIX+'/dp/dokumen/'+DP);r.page.get_by_role('heading',name='Riwayat perubahan & jurnal',exact=True).wait_for()
  ledger_before=ledger_snapshot(r,'before-allocation')
  before=read(r,'/orders/'+ORDER);before_invoice=read(r,'/invoices/'+invoice['document_id'])
  r.page.get_by_role('link',name='Alokasikan DP',exact=True).click()
  expect(r.page.get_by_role('combobox',name='DP sumber',exact=False)).to_have_value('UMP-2026-000001')
  expect(r.page.get_by_text(re.compile('Sisa DP pilihan:'))).to_contain_text('Rp20.000.000,00')
  choose(r,'Tagihan tujuan',invoice_number,keyboard=True)
  r.page.get_by_label('Tanggal',exact=True).fill('2026-12-02');r.page.get_by_label('Jumlah (Rp)',exact=True).fill('10000000')
  r.page.get_by_label('Referensi',exact=True).fill('Alokasi tagihan browser QA86')
  r.screenshot('allocation-preview');ack=save(r,'Simpan Alokasi','allocation10-million',double=True)
  facts=read(r,'/orders/'+ORDER);target=read(r,'/invoices/'+invoice['document_id'])
  need(int(before['advance_remaining_minor'])-int(facts['advance_remaining_minor'])==1000000000,'DP decrement incorrect')
  need(int(before_invoice['remaining_minor'])-int(target['remaining_minor'])==1000000000,'AP decrement incorrect')
  expect(r.page.get_by_text('DP sumber',exact=True)).to_be_visible();r.screenshot('allocation-detail')
  r.page.get_by_role('link',name='Ubah',exact=True).click();r.page.get_by_label('Jumlah (Rp)',exact=True).fill('8000000');r.page.get_by_label('Alasan koreksi',exact=False).fill('Koreksi alokasi uji menjadi delapan juta')
  save(r,'Simpan Alokasi','allocation-update8-million');r.screenshot('allocation-updated')
  r.page.get_by_role('link',name='Hapus',exact=True).click();r.page.get_by_label('Alasan hapus',exact=False).fill('Pembatalan alokasi data uji')
  save(r,'Hapus','allocation-delete');final=read(r,'/orders/'+ORDER);final_invoice=read(r,'/invoices/'+invoice['document_id'])
  need(final['advance_remaining_minor']==before['advance_remaining_minor']and final['payable_remaining_minor']==before['payable_remaining_minor'],'Allocation CRUD did not restore order balances')
  need(final_invoice['remaining_minor']==before_invoice['remaining_minor'],'Allocation CRUD did not restore invoice balance')
  ledger_after=ledger_snapshot(r,'after-allocation');unchanged_original_journals(ledger_before,ledger_after);need(ledger_after['balances']==ledger_before['balances'],'Allocation CRUD changed net ledger balances')
  r.screenshot('allocation-deleted');need(not r.rep['page_errors'],'Browser page error');r.rep['status']='PASS_BROWSER_ALLOCATION_CRUD_DOUBLECLICK'

def unknown_recovery(width):
 with Runtime('unknown-recovery-'+str(width),width)as r:
  r.login();r.goto(PREFIX+'/dp/pesanan/'+ORDER);r.page.get_by_role('heading',name=re.compile(r'^DP & alokasi')).wait_for()
  ledger_before=ledger_snapshot(r,'before-unknown-save')
  before=read(r,'/orders/'+ORDER);r.page.get_by_role('link',name=re.compile(r'Catat DP$')).click()
  r.page.get_by_label('Tanggal',exact=True).fill('2026-12-01');r.page.get_by_label('Jumlah (Rp)',exact=True).fill('1500000')
  choose(r,'Rekening pembayaran','1110',keyboard=True);choose(r,'Akun uang muka pemasok','P86_DP');r.page.get_by_label('Referensi',exact=True).fill('Pemulihan pembayaran browser QA86')
  command_url=ORIGIN+API+'/commands';dropped=[]
  def drop_request(route):
   dropped.append(route.request.post_data_json);r.event('FAULT_DROP_BEFORE_DISPATCH',command=dropped[-1]);route.abort('failed')
  r.context.route(command_url,drop_request)
  button=r.page.get_by_role('button',name='Simpan DP',exact=True);expect(button).to_be_enabled();button.click()
  r.page.get_by_role('heading',name='Periksa hasil penyimpanan',exact=True).wait_for();r.context.unroute(command_url,drop_request)
  expect(r.page.get_by_role('button',name='Perbaiki isian',exact=True)).to_be_enabled();r.screenshot('drop-request-recovery')
  # Refresh must keep exact original identity/payload; 404 is not permission to create anew.
  r.page.reload();r.page.get_by_role('heading',name='Periksa hasil penyimpanan',exact=True).wait_for();expect(r.page.get_by_role('button',name='Perbaiki isian',exact=True)).to_be_enabled()
  r.page.get_by_role('button',name='Perbaiki isian',exact=True).click()
  r.page.get_by_role('heading',name='Catat DP Pembelian',exact=True).wait_for();expect(r.page.get_by_label('Jumlah (Rp)',exact=True)).to_have_value('1500000,00')
  # Restored unsaved values must be guarded. Cancel the navigation dialog.
  r.page.once('dialog',lambda d:d.dismiss());r.page.get_by_role('button',name='Batal',exact=True).click();expect(r.page.get_by_role('heading',name='Catat DP Pembelian',exact=True)).to_be_visible()
  acks=[]
  def drop_ack(route):
   exact=route.request.post_data_json;need(exact['request_id']!=dropped[0]['request_id'],'Cancelled intent reused as new write')
   response=route.fetch();ack=response.json();r.event('FAULT_DROP_ACK_AFTER_COMMIT',command=exact,status=response.status,ack=ack);need(response.status in (200,201),'Cannot inject ACK loss after failed POST');acks.append(ack);route.abort('failed')
  r.context.route(command_url,drop_ack);button=r.page.get_by_role('button',name='Simpan DP',exact=True);expect(button).to_be_enabled();button.click()
  # Recovery immediately polls; it may resolve faster than a visible intermediate heading.
  r.page.wait_for_url(re.compile(re.escape(ORIGIN+PREFIX)+'/dp/dokumen/'+U+'$'));r.context.unroute(command_url,drop_ack)
  need(len(acks)==1,'ACK loss forwarded more than one financial request');ack=acks[0];need(r.page.url.endswith(ack['document_id']),'Recovery opened wrong document')
  r.page.get_by_role('heading',name='Riwayat perubahan & jurnal',exact=True).wait_for();facts=read(r,'/orders/'+ORDER)
  need(int(facts['advance_remaining_minor'])-int(before['advance_remaining_minor'])==150000000,'Unknown ACK created wrong number/amount');r.screenshot('recovered-detail')
  r.page.get_by_role('link',name='Ubah',exact=True).click();r.page.get_by_label('Jumlah (Rp)',exact=True).fill('1750000');r.page.get_by_label('Alasan koreksi',exact=False).fill('Koreksi pembayaran hasil pemulihan')
  save(r,'Simpan DP','recovered-DP-update');r.page.get_by_role('link',name='Hapus',exact=True).click();r.page.get_by_label('Alasan hapus',exact=False).fill('Hapus pembayaran contoh hasil pemulihan')
  save(r,'Hapus','recovered-DP-delete');final=read(r,'/orders/'+ORDER)
  need(final['advance_remaining_minor']==before['advance_remaining_minor']and final['payable_remaining_minor']==before['payable_remaining_minor'],'Recovered DP CRUD did not restore balances')
  ledger_after=ledger_snapshot(r,'after-recovered-crud');unchanged_original_journals(ledger_before,ledger_after);need(ledger_after['balances']==ledger_before['balances'],'Recovered DP CRUD changed net ledger balances')
  r.screenshot('recovered-deleted');need(not r.rep['page_errors'],'Browser page error');r.rep['status']='PASS_BROWSER_DROP_REQUEST_CANCEL_RESTORE_DROP_ACK_UPDATE_DELETE'

def geometry(width):
 with Runtime('geometry-'+str(width),width)as r:
  r.login();r.goto(PREFIX+'/dp/pesanan/'+ORDER);r.page.locator('.transaction-list').wait_for()
  def measure(label):
   value=r.page.evaluate('''()=>{const b=e=>{const r=e.getBoundingClientRect();return{top:r.top,bottom:r.bottom,height:r.height}};return{windowScrollY:scrollY,toolbar:b(document.querySelector('#app-toolbar')),h1:b(document.querySelector('h1')),active:document.activeElement.tagName,activeBox:b(document.activeElement),scrollers:[...document.querySelectorAll('*')].filter(e=>e.scrollTop>0).map(e=>({tag:e.tagName,class:e.className,y:e.scrollTop}))}}''');r.event('VIEWPORT_GEOMETRY',label=label,value=value);return value
  r.page.evaluate('''()=>{scrollTo(0,0);for(const e of document.querySelectorAll('*'))if(e.scrollTop)e.scrollTop=0;document.activeElement?.blur()}''')
  first=measure('list-at-zero');need(first['h1']['top']>=first['toolbar']['bottom'],'H1 hidden by toolbar at zero scroll');r.page.screenshot(path=str(r.out/'list-viewport-zero.png'),full_page=False)
  r.goto(PREFIX+'/dp/pesanan/'+ORDER+'/baru/allocation?advance='+DP);r.page.get_by_role('combobox',name='DP sumber',exact=False).wait_for()
  r.page.evaluate('''()=>{scrollTo(0,0);for(const e of document.querySelectorAll('*'))if(e.scrollTop)e.scrollTop=0;document.activeElement?.blur()}''')
  second=measure('form-at-zero');need(second['h1']['top']>=second['toolbar']['bottom'],'H1 hidden by toolbar on form at zero');r.page.screenshot(path=str(r.out/'form-viewport-zero.png'),full_page=False)
  r.page.get_by_label('Referensi',exact=True).focus();focused=measure('native-focus-reference')
  need(focused['activeBox']['top']>=focused['toolbar']['bottom']and focused['activeBox']['bottom']<=844,'Focused field hidden behind toolbar/outside viewport');r.page.screenshot(path=str(r.out/'focused-field-viewport.png'),full_page=False)
  menu=r.page.get_by_role('button',name='Menu',exact=True);menu.click();expect(r.page.get_by_role('dialog')).to_be_visible();r.page.keyboard.press('Escape');expect(r.page.get_by_role('dialog')).not_to_be_visible();expect(menu).to_be_focused()
  r.rep['status']='PASS_MOBILE_ZERO_SCROLL_HEADING_FIELD_MENU_GEOMETRY'

if __name__=='__main__':
 mode=sys.argv[1];width=int(sys.argv[2]);need(width in [390,1366],'Unsupported requested viewport')
 if mode=='probe':probe(width,sys.argv[3]if len(sys.argv)>3 else'a')
 elif mode=='advance-crud':advance_crud(width)
 elif mode=='allocation-crud':allocation_crud(width)
 elif mode=='unknown-recovery':unknown_recovery(width)
 elif mode=='geometry':geometry(width)
 else:raise ValueError('Unknown explicit QA phase')
