import json,re,sys
from pathlib import Path
from browser_runtime import Browser,ORIGIN,FOLDER
from read_only import snapshot,public,read
BASE='/pembelian/penyelesaian/uangsupplier'
SUP='ab897c74-f20c-49d2-bb33-dd726747dd7f'
width=1366;name='qa-independent-asset-refund-1366'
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

def submit(b,label,case,double=False):
 p=b.page;btn=ready(b,label);b.rep['intents'].append(dict(case=case,url=p.url,button=label,form=p.locator('form.supplier-money-form').inner_text()));b.save();p.screenshot(path=str(b.out/(case+'-before.png')),full_page=True)
 with p.expect_response(lambda r:r.request.method=='POST'and r.url.endswith('/supplier-money/commands'))as response:
  if double:btn.dblclick()
  else:btn.click()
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

source='2ff657b498813897559031665e320dc70fb3a8c68cc7b6b411facf5e5fea5e86';schema='e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6'
runtime=json.loads((FOLDER/'HTTP-RUNTIME-START.json').read_text());assert runtime['source_sha256']==source and runtime['module'][1]==schema
seed=json.loads((FOLDER/'ASSET-REFUND-SOURCE-RESUME.json').read_text());assert seed['status']=='PASS_NEW_SYNTHETIC_ASSET_DP_SOURCE'
source_event='7a1e0f76-98e3-46b8-a599-6b4cd4d68cf9';dp_number='PB-2026-000008'
def available():return next(x for x in public('advances')['items']if x['source']['advance_event_id']==source_event)
def fill(b,amount):
 choose(b.page,'DP sumber',dp_number);choose(b.page,'Rekening penerimaan','1130');b.page.get_by_label('Jumlah yang diterima (Rp)',exact=True).fill(amount);b.page.get_by_label('Referensi',exact=True).fill('QA independen refund DP aset')
with Browser(name,width)as b:
 b.rep.update(browser_version=b.browser.version,source_sha256=source,financial_schema=schema);b.save();before=snap(b,'before');assert before['journals']==93
 sources_before=public('advances');invoices_before=public('invoices',supplier_id=SUP);dp=available();assert dp['source']['scope']=='asset_purchase'and dp['source']['owner_document_id']==seed['source_order']and dp['remaining_minor']=='20000000'
 b.rep['source_before']=dp;b.rep['invoices_before']=invoices_before;b.save();b.login();b.goto(BASE);b.page.get_by_role('link',name='Terima sisa DP',exact=True).click();fill(b,'1000');ready(b,'Simpan Refund');cancel(b);b.page.get_by_role('link',name='Terima sisa DP',exact=True).wait_for()
 assert snap(b,'cancelled')==before and public('advances')==sources_before;b.event('PASS Batal filled asset refund has no write')
 b.page.get_by_role('link',name='Terima sisa DP',exact=True).click();fill(b,'1000');b.event('Create will use a user double-click, receipt observed, no induced lost ACK')
 ack=submit(b,'Simpan Refund','asset-refund-create-doubleclick',double=True);after=snap(b,'created');effects(before,after,{'1130':100000,'1400':-100000});assert after['journals']==94 and available()['remaining_minor']=='19900000';history(b,ack,1,1)
 b.page.get_by_role('link',name='Ubah',exact=True).click();b.page.get_by_label('Jumlah yang diterima (Rp)',exact=True).fill('800');choose(b.page,'Rekening penerimaan','1120');b.page.get_by_label('Alasan koreksi',exact=True).fill('QA koreksi refund aset milik sendiri')
 ack2=submit(b,'Simpan Perubahan','asset-refund-update');after2=snap(b,'updated');effects(before,after2,{'1120':80000,'1400':-80000});assert after2['journals']==96 and available()['remaining_minor']=='19920000';history(b,ack2,2,3)
 deleted(b,ack2);after3=snap(b,'deleted');effects(before,after3,{});assert after3['journals']==97;history(b,ack,3,4)
 assert public('advances')==sources_before and public('invoices',supplier_id=SUP)==invoices_before and available()['remaining_minor']=='20000000';assert public('detail',id=ack['document_id'])['summary']['status']=='deleted'
 rpc=[json.loads(x)for x in(b.out/'rpc.jsonl').read_text().splitlines()];commands=[x for x in rpc if x['method']=='POST'and x['path'].endswith('/commands')and x['phase']=='HTTP_OBSERVED'];assert len(commands)==3 and all(x['status']==201 for x in commands);assert len({x['request_body']['request_id']for x in commands})==3
 assert commands[0]['request_body']['input']['source']['scope']=='asset_purchase';assert len([x for x in commands if x['request_body']['action']=='create'])==1
 assert not b.rep['page_errors']and not b.rep['blocked_requests']and not b.rep['external_requests'];b.rep.update(status='PASS_BROWSER_ASSET_REFUND_LIFECYCLE_DOUBLECLICK',owned_documents=[ack['document_id']],commands=commands,source_after=available(),invoices_after=invoices_before);b.event('PASS asset refund lifecycle and double-click exactly one create, own parent reversed, source intact, balances restored',journals_before=93,journals_after=97)
print('PASS asset refund desktop, source unchanged, 4 balanced audit journals, browser resources closed')
