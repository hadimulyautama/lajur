import json,re,sys
from pathlib import Path
from browser_runtime import Browser,ORIGIN,FOLDER
from read_only import snapshot,public,read
BASE='/pembelian/penyelesaian/uangsupplier'
SUP='ab897c74-f20c-49d2-bb33-dd726747dd7f'
width=int(sys.argv[1]);resume=len(sys.argv)>2;name='qa-independent-financial-'+str(width)+('-resume1'if resume else'')
def choose(p,label,text):
 box=p.get_by_role('combobox',name=label,exact=False);box.click();box.fill(text)
 option=p.get_by_role('option').filter(has_text=text).first;option.wait_for();option.click();box.press('Tab')
def snap(b,key):
 v=snapshot();b.rep.setdefault('snapshots',{})[key]=v;b.save();return v
def effects(before,after,changes):
 for k in set(before['gl'])|set(after['gl'])|set(changes):assert int(after['gl'].get(k,'0'))-int(before['gl'].get(k,'0'))==changes.get(k,0),(k,before['gl'].get(k),after['gl'].get(k),changes)
 assert before['stock']==after['stock']and before['assets']==after['assets']
def ready(b,label):
 btn=b.page.get_by_role('button',name=label,exact=True);btn.wait_for();from playwright.sync_api import expect;expect(btn).to_be_enabled(timeout=30000)
 impact=b.page.get_by_role('region',name='Dampak sebelum Simpan')
 if not impact.count():impact=b.page.locator('section[aria-label="Dampak sebelum Simpan"]')
 b.event('Impact ready '+label,text=impact.inner_text());return btn

def submit(b,label,case):
 p=b.page;btn=ready(b,label);b.rep['intents'].append(dict(case=case,url=p.url,button=label,form=p.locator('form.supplier-money-form').inner_text()));b.save();p.screenshot(path=str(b.out/(case+'-before.png')),full_page=True)
 with p.expect_response(lambda r:r.request.method=='POST'and r.url.endswith('/supplier-money/commands'))as response:btn.click()
 r=response.value;body=r.json();b.event(case+' response',status=r.status,receipt=body);assert r.status in (200,201),body
 p.wait_for_url(re.compile(re.escape(ORIGIN+BASE)+r'/dokumen/'+body['document_id']+'$'))
 p.get_by_role('heading',name=body['number'],exact=True).wait_for();return body

def history(b,ack,total,journals):
 v=public('history',id=ack['document_id']);assert v['pagination']['total']==total;ids=[j for e in v['items']for j in e['journal_ids']];assert len(ids)==journals
 q=','.join("'"+x+"'::uuid"for x in ids)
 gl=read("SELECT coalesce(jsonb_agg(z),'[]')FROM(SELECT jurnal_id,sum(debit)::text debit,sum(kredit)::text kredit FROM lajur.baris_jurnal WHERE jurnal_id IN("+q+")GROUP BY jurnal_id)z")
 assert len(gl)==journals and all(x['debit']==x['kredit']for x in gl);b.event('History and balanced journals',document=ack['document_id'],history=v,journal_sums=gl)

def cancel(b):
 b.page.once('dialog',lambda d:d.accept());b.page.get_by_role('button',name='Batal',exact=True).click()

def deleted(b,ack):
 b.page.get_by_role('link',name='Hapus',exact=True).click();b.page.get_by_label('Alasan hapus',exact=True).fill('QA independen mengembalikan saldo fixture sendiri')
 return submit(b,'Hapus','delete-'+ack['number'])
with Browser(name,width)as b:
 b.rep['browser_version']=b.browser.version;b.save();b.login();b.goto(BASE);before=snap(b,'before')
 if resume:
  prior=json.loads((FOLDER/'browser/qa-independent-financial-1366/receipt.json').read_text());before=prior['snapshots']['before'];refund=next(e['receipt']for e in prior['events']if e['name']=='refund-create response');b.goto(BASE+'/dokumen/'+refund['document_id']);b.page.get_by_role('heading',name=refund['number'],exact=True).wait_for();b.event('Resumed known successful refund without repeat POST',receipt=refund)
 else:
  # A filled cancel is an operator cancellation, not a command.
  b.page.get_by_role('link',name='Terima sisa DP',exact=True).click();choose(b.page,'DP sumber','UMP-2026-000001');choose(b.page,'Rekening penerimaan','1130');b.page.get_by_label('Jumlah yang diterima (Rp)',exact=True).fill('1000');ready(b,'Simpan Refund');cancel(b)
  b.page.get_by_role('link',name='Terima sisa DP',exact=True).wait_for();assert snap(b,'after_cancel')==before;b.event('Batal refund no writes PASS')
  b.page.get_by_role('link',name='Terima sisa DP',exact=True).click();choose(b.page,'DP sumber','UMP-2026-000001');choose(b.page,'Rekening penerimaan','1130');b.page.get_by_label('Jumlah yang diterima (Rp)',exact=True).fill('1000');b.page.get_by_label('Referensi',exact=True).fill('QA independen refund '+str(width))
  refund=submit(b,'Simpan Refund','refund-create')
 after=snap(b,'refund_created');effects(before,after,{'1130':100000,'1400':-100000});assert after['journals']==before['journals']+1;history(b,refund,1,1)
 b.page.get_by_role('link',name='Ubah',exact=True).click();b.page.get_by_label('Jumlah yang diterima (Rp)',exact=True).fill('800');choose(b.page,'Rekening penerimaan','1120');b.page.get_by_label('Alasan koreksi',exact=True).fill('QA koreksi jumlah dan rekening milik dokumen sendiri')
 refund2=submit(b,'Simpan Perubahan','refund-update');after2=snap(b,'refund_updated');effects(before,after2,{'1120':80000,'1400':-80000});history(b,refund2,2,3)
 deleted(b,refund2);after3=snap(b,'refund_deleted');effects(before,after3,{});history(b,refund,3,4);assert public('detail',id=refund['document_id'])['summary']['status']=='deleted'
 # two official picker invoices, only small allocations on new QA payment parent
 b.goto(BASE);b.page.get_by_role('link',name='＋ Bayar beberapa tagihan',exact=True).click();choose(b.page,'Pemasok','CV Integrasi Bank61')
 for number in ['PA-2026-000017','PA-2026-000015']:
  choose(b.page,'Tambahkan tagihan',number);b.page.get_by_label('Jumlah untuk '+number,exact=True).fill('1000')
 choose(b.page,'Rekening pembayaran','1130');b.page.get_by_label('Referensi',exact=True).fill('QA independen bulk '+str(width));invoices_before=public('invoices',supplier_id=SUP);b.rep['invoices_before']=invoices_before;b.save()
 bulk=submit(b,'Simpan Pembayaran','bulk-create');after4=snap(b,'bulk_created');effects(before,after4,{'1130':-200000,'2100':200000});history(b,bulk,1,1)
 def remain():return {x['number']:int(x['remaining_minor'])for x in public('invoices',supplier_id=SUP)['items']}
 orig={x['number']:int(x['remaining_minor'])for x in invoices_before['items']};r=remain();assert r['PA-2026-000017']==orig['PA-2026-000017']-100000 and r['PA-2026-000015']==orig['PA-2026-000015']-100000
 b.page.get_by_role('link',name='Ubah',exact=True).click();b.page.get_by_label('Jumlah untuk Tagihan tersimpan 1',exact=True).fill('500');b.page.get_by_label('Alasan koreksi',exact=True).fill('QA koreksi alokasi dokumen sendiri')
 bulk2=submit(b,'Simpan Perubahan','bulk-alloc-update');after5=snap(b,'bulk_alloc_updated');effects(before,after5,{'1130':-150000,'2100':150000});history(b,bulk2,2,3)
 b.page.get_by_role('link',name='Ubah',exact=True).click();choose(b.page,'Rekening pembayaran','1120');b.page.get_by_label('Alasan koreksi',exact=True).fill('QA koreksi rekening dokumen sendiri')
 bulk3=submit(b,'Simpan Perubahan','bulk-bank-update');after6=snap(b,'bulk_bank_updated');effects(before,after6,{'1120':-150000,'2100':150000});history(b,bulk3,3,5)
 deleted(b,bulk3);final=snap(b,'final');effects(before,final,{});assert remain()==orig;history(b,bulk,4,6);assert final['journals']==before['journals']+10
 b.rep['owned_documents']=[refund['document_id'],bulk['document_id']];b.rep['status']='PASS_BROWSER_FINANCIAL_LIFECYCLE';b.event('PASS refund and two-invoice bulk lifecycle; own QA parents reversed; balances restored',journals_added=10)
