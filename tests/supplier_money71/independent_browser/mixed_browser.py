import json,re,sys
from pathlib import Path
from browser_runtime import Browser,ORIGIN,FOLDER
from read_only import snapshot,public,read
BASE='/pembelian/penyelesaian/uangsupplier'
SUP='ab897c74-f20c-49d2-bb33-dd726747dd7f'
width=1366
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

import traceback
OUT=FOLDER/'browser/qa-independent-mixed-final.json';assert not OUT.exists(),'Read saved phase/ACK before any continuation; do not repeat uncertain writes'
RUNTIME=json.loads((FOLDER/'HTTP-RUNTIME-START.json').read_text());assert RUNTIME['source_sha256']=='e92ae091e0b6bd6365fd6475909ea9300037ad469a61869a5ab0bbe22cff2524'
assert RUNTIME['module'][1]=='e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6'and RUNTIME['database']=='lajur_supplier71_http_bcf0c53f266d'
ORACLE=json.loads((FOLDER/'browser/qa-independent-mixed-bulk-oracle.json').read_text());selected=ORACLE['sources'];source_ids=[x['source']['document_id']for x in selected];assert len(set(source_ids))==3
before=snapshot();assert before['journals']==102
all_invoices=public('invoices',supplier_id=SUP);advances=public('advances');by_id={x['source']['document_id']:x for x in all_invoices['items']}
assert all(by_id[x['source']['document_id']]==x for x in selected)
state=dict(status='STARTED_ONE_PARENT_MIXED_BROWSER',source_sha256=RUNTIME['source_sha256'],binary_sha256=RUNTIME['binary_sha256'],financial_schema=RUNTIME['module'][1],database=RUNTIME['database'],before=before,sources=selected,phases={},current=None,intents=[],limitations=['Not hosted Beta or physical mobile','Chromium only, no WebKit/Safari claim','No forced lost ACK or POST replay in this run'])
parent=None

def save():
 tmp=OUT.with_suffix('.tmp');tmp.write_text(json.dumps(state,indent=2,default=str)+'\n');tmp.replace(OUT)
def geometry(b,label):
 v=b.page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})');assert v['width']==b.width and v['scroll']<=v['width'];b.event('No horizontal page overflow '+label,geometry=v);return v

def submit(b,label,case):
 p=b.page;btn=ready(b,label)
 rpc=[json.loads(x)for x in(b.out/'rpc.jsonl').read_text().splitlines()]
 preview=next(x for x in reversed(rpc)if x['path'].endswith('/preview')and x['phase']=='HTTP_OBSERVED'and x['status']==200)
 command=preview['request_body']|{'fingerprint':preview['response']['fingerprint']}
 assert command['kind']=='batch_payment'and command['revision']=={'create':0,'allocation':1,'bank':2,'delete':3}[case]
 if case!='delete':
  assert command['input']['supplier_id']==SUP and len(command['input']['allocations'])==3
  assert [a['source']for a in command['input']['allocations']]==[x['source']for x in selected]
  assert command['input']['amount_minor']==('300000'if case=='create'else'225000')
 b.rep['intents'].append(dict(case=case,command=command,preview=preview['response']));b.save();state['intents'].append(dict(case=case,command=command,state='SAVED_BEFORE_ONE_UI_CLICK'));save()
 geometry(b,'form '+case);p.screenshot(path=str(b.out/(case+'-before.png')),full_page=True)
 with p.expect_response(lambda r:r.request.method=='POST'and r.url.endswith('/supplier-money/commands'))as response:btn.click()
 r=response.value;ack=r.json();b.event('Observed '+case+' response',status=r.status,receipt=ack);state['intents'][-1].update(state='HTTP_RESPONSE_OBSERVED',status=r.status,response=ack);save();assert r.status==201,ack
 outcome=p.evaluate("""async ({id,company})=>{const r=await fetch('/api/v1/purchasing/supplier-money/requests/'+id,{credentials:'same-origin',cache:'no-store',headers:{'Accept':'application/json','X-Lajur-Company':company}});return {status:r.status,body:await r.json()};}""",dict(id=command['request_id'],company=command['company_id']))
 assert outcome['status']==200 and outcome['body']['document_id']==ack['document_id']and outcome['body']['event_id']==ack['event_id']and outcome['body']['revision']==ack['revision'];state['intents'][-1].update(state='ACK_AND_REQUEST_STATUS_MATCHED',readback=outcome);save();b.event('Request status matched without retry',outcome=outcome)
 p.wait_for_url(re.compile(re.escape(ORIGIN+BASE)+r'/dokumen/'+ack['document_id']+'$'));p.get_by_role('heading',name=ack['number'],exact=True).wait_for();return ack

def check_financial(b,case,amounts,account,journals,total_history,total_journals):
 current=snapshot();delta={}if not sum(amounts)else{account:-sum(amounts),'2100':sum(amounts)};effects(before,current,delta);assert current['journals']==journals
 now=public('invoices',supplier_id=SUP);current_ids={x['source']['document_id']:x for x in now['items']}
 for item,amount in zip(selected,amounts):
  source_id=item['source']['document_id'];assert int(current_ids[source_id]['remaining_minor'])==int(item['remaining_minor'])-amount
  assert current_ids[source_id]['source']==item['source']
 assert [x for x in now['items']if x['source']['document_id']not in source_ids]==[x for x in all_invoices['items']if x['source']['document_id']not in source_ids]
 assert public('advances')==advances
 history(b,parent,total_history,total_journals);geometry(b,'detail '+case);b.page.screenshot(path=str(b.out/(case+'-detail.png')),full_page=True)
 state['phases'][case]=dict(snapshot=current,invoices=[current_ids[x]for x in source_ids],width=b.width,browser=b.browser.version,parent=parent);save()

save()
try:
 for case,width in [('create',1366),('allocation',390),('bank',1366),('delete',390)]:
  state['current']=case;save()
  with Browser('qa-independent-mixed-'+case+'-'+str(width),width)as b:
   b.rep.update(browser_version=b.browser.version,source_sha256=RUNTIME['source_sha256'],financial_schema=RUNTIME['module'][1]);b.save();b.login();b.goto(BASE)
   if case=='create':
    b.page.get_by_role('link',name='＋ Bayar beberapa tagihan',exact=True).click();choose(b.page,'Pemasok','CV Integrasi Bank61')
    for item in selected:
     choose(b.page,'Tambahkan tagihan',item['number']);b.page.get_by_label('Jumlah untuk '+item['number'],exact=True).fill('1000')
    choose(b.page,'Rekening pembayaran','1130');b.page.get_by_label('Referensi',exact=True).fill('QA mixed tiga jenis tagihan satu parent')
    parent=submit(b,'Simpan Pembayaran',case);check_financial(b,case,[100000,100000,100000],'1130',103,1,1)
   else:
    b.page.get_by_role('link').filter(has_text=parent['number']).first.click();b.page.get_by_role('heading',name=parent['number'],exact=True).wait_for();geometry(b,'opened detail '+case)
    b.page.get_by_role('link',name='Hapus'if case=='delete'else'Ubah',exact=True).click()
    if case=='allocation':
     for index,amount in enumerate(['500','750','1000'],1):b.page.get_by_label('Jumlah untuk Tagihan tersimpan '+str(index),exact=True).fill(amount)
     b.page.get_by_label('Alasan koreksi',exact=True).fill('QA koreksi alokasi tiga jenis tagihan pada parent sendiri');parent=submit(b,'Simpan Perubahan',case);check_financial(b,case,[50000,75000,100000],'1130',105,2,3)
    elif case=='bank':
     choose(b.page,'Rekening pembayaran','1120');b.page.get_by_label('Alasan koreksi',exact=True).fill('QA pindah rekening pembayaran mixed parent sendiri');parent=submit(b,'Simpan Perubahan',case);check_financial(b,case,[50000,75000,100000],'1120',107,3,5)
    else:
     b.page.get_by_label('Alasan hapus',exact=True).fill('QA membalik hanya parent pembayaran mixed milik sendiri');parent=submit(b,'Hapus',case);check_financial(b,case,[0,0,0],'1120',108,4,6)
   assert not b.rep['page_errors']and not b.rep['blocked_requests']and not b.rep['external_requests'];b.rep['status']='PASS_MIXED_BROWSER_PHASE_'+case.upper();b.save()
  state['phases'][case]['all_browser_resources_closed']=True;save()
 assert public('invoices',supplier_id=SUP)==all_invoices and public('detail',id=parent['document_id'])['summary']['status']=='deleted'
 assert len(state['intents'])==4 and len({x['command']['request_id']for x in state['intents']})==4
 state.update(status='PASS_ONE_PARENT_THREE_INVOICE_SCOPES_BROWSER',current=None,final=snapshot(),owned_document=parent['document_id'],all_owned_browser_resources_closed=True,financial_balances_restored=True);save();print(json.dumps(dict(status=state['status'],owned_document=parent['document_id'],number=parent['number'],journals_before=102,journals_after=108,browser=state['phases']['create']['browser'],viewports=[1366,390])))
except BaseException as error:
 state.update(status='STOP_MIXED_BROWSER_RECONCILE_NO_RETRY',error_type=type(error).__name__,error=str(error)[:2500],traceback=traceback.format_exc()[-4000:]);save()
 try:
  state['read_only_after_error']=snapshot()
  if state['intents']:
   command=state['intents'][-1]['command']
   try:state['request_readback_after_error']=public('request',id=command['request_id'])
   except Exception as e:state['request_readback_error']=str(e)[:1800]
  save()
 except Exception as e:state['reconcile_read_error']=str(e)[:1800];save()
 print(json.dumps(dict(status=state['status'],current=state['current'],error=state['error'])));raise
