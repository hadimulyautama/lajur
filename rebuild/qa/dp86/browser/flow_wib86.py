"""Targeted business-day delta. Does not replay any prior QA financial intent."""
from flow86 import choose,save,read,ledger_snapshot,unchanged_original_journals,ORDER
from runtime_wib86 import *
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo

def filled(r,today,amount='1234,56'):
 r.page.get_by_label('Tanggal',exact=True).fill(today);r.page.get_by_label('Jumlah (Rp)',exact=True).fill(amount)
 choose(r,'Rekening pembayaran','1110',keyboard=True);choose(r,'Akun uang muka pemasok','P86_DP')
 r.page.get_by_label('Referensi',exact=True).fill('Pembayaran WIB '+str(r.width))

def main(width):
 with Runtime('wib-delta-'+str(width),width)as r:
  r.login();r.goto(PREFIX+'/dp/pesanan/'+ORDER);r.page.locator('.transaction-list').wait_for()
  before=read(r,'/orders/'+ORDER);ledger_before=ledger_snapshot(r,'before-WIB-delta')
  r.page.get_by_role('link',name=re.compile(r'Catat DP$')).click();field=r.page.get_by_label('Tanggal',exact=True)
  today=field.input_value();expected=datetime.now(ZoneInfo('Asia/Jakarta')).date().isoformat();need(today==expected,'Default browser day differs from WIB');need(field.get_attribute('max')==today,'Date max not business today')
  filled(r,today);expect(r.page.get_by_role('button',name='Simpan DP',exact=True)).to_be_enabled()
  r.page.once('dialog',lambda d:d.accept());r.page.get_by_role('button',name='Batal',exact=True).click();after_cancel=read(r,'/orders/'+ORDER);need(after_cancel==before,'Batal wrote a financial change');r.event('WIB_FILLED_BATAL_NO_WRITE_PASS',today=today)
  r.page.get_by_role('link',name=re.compile(r'Catat DP$')).click();filled(r,today)
  tomorrow=(datetime.fromisoformat(today)+timedelta(days=1)).date().isoformat();field=r.page.get_by_label('Tanggal',exact=True);field.fill(tomorrow)
  # Wait for the real preview validation, not only browser max/native blocking.
  expect(r.page.get_by_role('alert').filter(has_text='Tanggal tidak boleh di masa depan.')).to_be_visible()
  expect(r.page.get_by_role('button',name='Simpan DP',exact=True)).to_be_disabled();need(field.evaluate('(e)=>e.validity.rangeOverflow'),'Tomorrow lacks native max validation')
  r.event('WIB_TOMORROW_REJECTED_NO_COMMAND',today=today,tomorrow=tomorrow);r.screenshot('tomorrow-rejected')
  field.fill(today);expect(r.page.get_by_role('button',name='Simpan DP',exact=True)).to_be_enabled();r.screenshot('today-ready')
  ack=save(r,'Simpan DP','WIB-create-'+str(width),double=True);need(r.page.get_by_text(today[8:10]+'-'+today[5:7]+'-'+today[:4],exact=True).count()>0,'Stored date differs from WIB input')
  after_create=ledger_snapshot(r,'after-WIB-create');need(len(after_create['journals'])==len(ledger_before['journals'])+1,'Doubleclick created more than one journal')
  # The current browser's official session/CSRF is used in memory. No token is
  # returned to the runner or evidence. This is exact financial request replay.
  posts=[x for x in r.rep['rpc']if x['method']=='POST'and x['path']==API+'/commands'];need(len(posts)==1,'Unexpected initial command count');exact=posts[0]['input']
  r.event('INTENT_EXACT_REPLAY_AFTER_ACK',request_id=exact['request_id'],document_id=exact['document_id'])
  replay=r.page.evaluate('''async q=>{const b=await fetch(q.api+'/bootstrap',{credentials:'same-origin',cache:'no-store',headers:{Accept:'application/json','X-Lajur-Company':q.company}});const session=await b.json();if(!b.ok)return{status:b.status};const response=await fetch(q.api+'/commands',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{Accept:'application/json','Content-Type':'application/json','X-Lajur-Company':q.company,'X-CSRF-Token':session.csrf_token},body:JSON.stringify(q.command)});return{status:response.status,data:await response.json()}}''',dict(api=API,company=exact['company_id'],command=exact))
  r.event('EXACT_REPLAY_RECEIPT',result=replay);need(replay['status']in[200,201]and replay['data']['replayed']and replay['data']['document_id']==ack['document_id']and replay['data']['event_id']==ack['event_id'],'Exact replay did not return same ACK')
  after_replay=ledger_snapshot(r,'after-exact-WIB-replay');need(after_replay==after_create,'Exact replay mutated journals or balances')
  r.page.get_by_role('link',name='Ubah',exact=True).click();r.page.get_by_label('Jumlah (Rp)',exact=True).fill('1235,56');r.page.get_by_label('Alasan koreksi',exact=False).fill('Koreksi uji tanggal WIB');need(r.page.get_by_label('Tanggal asal',exact=True).input_value()==today,'Correction changed original WIB date')
  save(r,'Simpan DP','WIB-update-'+str(width));r.page.get_by_role('link',name='Hapus',exact=True).click();r.page.get_by_label('Alasan hapus',exact=False).fill('Pembatalan data uji tanggal WIB');save(r,'Hapus','WIB-delete-'+str(width))
  final=read(r,'/orders/'+ORDER);need(final['advance_remaining_minor']==before['advance_remaining_minor']and final['payable_remaining_minor']==before['payable_remaining_minor'],'WIB CRUD did not restore net source balances')
  ledger_final=ledger_snapshot(r,'after-WIB-delete');unchanged_original_journals(ledger_before,ledger_final);need(ledger_final['balances']==ledger_before['balances'],'WIB CRUD did not restore ledger');need(not r.rep['page_errors'],'Unexpected page error');r.screenshot('deleted-same-date')
  r.rep['status']='PASS_WIB_TODAY_TOMORROW_BATAL_DOUBLECLICK_REPLAY_CORRECTION_DELETE'

if __name__=='__main__':
 width=int(sys.argv[1]);need(width in[390,1366],'Unsupported width');main(width)
