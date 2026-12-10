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

import threading,time,traceback
OUT=FOLDER/'browser/qa-independent-http-race-final.json';assert not OUT.exists()
runtime=json.loads((FOLDER/'HTTP-RUNTIME-START.json').read_text());assert runtime['source_sha256']=='2ff657b498813897559031665e320dc70fb3a8c68cc7b6b411facf5e5fea5e86'
assert runtime['module'][1]=='e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6'
BEFORE=snapshot();assert BEFORE['journals']==97
SOURCES=public('advances');INVOICES=public('invoices',supplier_id=SUP);SOURCE=next(x for x in SOURCES['items']if x['source']['advance_event_id']=='7a1e0f76-98e3-46b8-a599-6b4cd4d68cf9');assert SOURCE['remaining_minor']=='20000000'
report={'status':'PREPARING_TWO_INDEPENDENT_AUTHENTICATED_BROWSER_PROXIES','runtime_source_sha256':runtime['source_sha256'],'financial_schema':runtime['module'][1],'database':runtime['database'],'before':BEFORE,'source_before':SOURCE,'cases':{},'financial_commands_planned':2}
report_lock=threading.Lock();PREPARED=threading.Barrier(3,timeout=55);OBSERVED=threading.Barrier(3,timeout=55);DECIDED=threading.Event();cleanup_ok=False

def save():OUT.write_text(json.dumps(report,indent=2,default=str)+'\n')
def update(key,value):
 with report_lock:report[key]=value;save()
def case_update(which,**values):
 with report_lock:report['cases'].setdefault(which,{}).update(values);save()
def status_fetch(b,request_id):
 return b.page.evaluate("""async ({id,company})=>{const r=await fetch('/api/v1/purchasing/supplier-money/requests/'+id,{credentials:'same-origin',cache:'no-store',headers:{'Accept':'application/json','X-Lajur-Company':company}});return {status:r.status,body:await r.json()};}""",dict(id=request_id,company=SOURCE['source']and '831c5c06-9595-4019-b496-bf1d363050a6'))
def worker(which):
 try:
  with Browser('qa-independent-http-race-'+which,1366)as b:
   b.rep['browser_version']=b.browser.version;b.save();b.login();b.goto(BASE);b.page.get_by_role('link',name='Terima sisa DP',exact=True).click();choose(b.page,'DP sumber',SOURCE['number']);choose(b.page,'Rekening penerimaan','1130');b.page.get_by_label('Jumlah yang diterima (Rp)',exact=True).fill('120000');b.page.get_by_label('Referensi',exact=True).fill('QA race HTTP refund aset '+which);btn=ready(b,'Simpan Refund')
   lines=[json.loads(x)for x in(b.out/'rpc.jsonl').read_text().splitlines()];preview=next(x for x in reversed(lines)if x['path'].endswith('/preview')and x['phase']=='HTTP_OBSERVED'and x['status']==200);cmd=preview['request_body']|{'fingerprint':preview['response']['fingerprint']}
   assert cmd['input']['source']==SOURCE['source']and cmd['input']['amount_minor']=='12000000';effect=preview['response']['advance_effects'][0];assert effect['before_minor']=='20000000'and effect['after_minor']=='8000000'
   (b.out/'planned-create-command.json').write_text(json.dumps(cmd,indent=2)+'\n');b.rep['intents'].append(dict(case='bounded-concurrent-create',command=cmd,preview=preview['response']));b.save()
   case_update(which,proxy_url=b.proxy.url,proxy_object=id(b.proxy),mutex_object=id(b.proxy.lock),prepared_command=cmd,preview=preview['response'],browser_version=b.browser.version)
   original=b.rpc.request
   def timed(method,path,**kwargs):
    is_create=method=='POST'and path.endswith('/supplier-money/commands')and json.loads(kwargs.get('content',b'{}'))['action']=='create'
    if not is_create:return original(method,path,**kwargs)
    sent=json.loads(kwargs['content']);assert sent==cmd
    started=time.perf_counter();case_update(which,client_request_started=started)
    try:return original(method,path,**kwargs)
    finally:case_update(which,client_request_finished=time.perf_counter())
   b.rpc.request=timed
   PREPARED.wait()
   with b.page.expect_response(lambda r:r.request.method=='POST'and r.url.endswith('/supplier-money/commands'))as response:btn.click()
   r=response.value;ack=r.json();b.event('Concurrent create observed',status=r.status,response=ack);case_update(which,result={'status':r.status,'body':ack})
   observed=status_fetch(b,cmd['request_id']);case_update(which,request_status=observed);b.event('Request status read before any retry',request_id=cmd['request_id'],result=observed)
   OBSERVED.wait();assert DECIDED.wait(55)
   if cleanup_ok and r.status==201:
    assert observed['status']==200 and observed['body']['document_id']==cmd['document_id'];b.goto(BASE+'/dokumen/'+cmd['document_id']);b.page.get_by_role('heading',name=ack['number'],exact=True).wait_for();deleted_ack=deleted(b,ack);history(b,deleted_ack,2,2);case_update(which,cleanup=deleted_ack)
   elif cleanup_ok:
    assert r.status in(400,409,422)and observed['status']==404
    absent=b.page.evaluate("""async ({id,company})=>{const r=await fetch('/api/v1/purchasing/supplier-money/documents/'+id,{credentials:'same-origin',cache:'no-store',headers:{'X-Lajur-Company':company}});return {status:r.status,body:await r.json()};}""",dict(id=cmd['document_id'],company=cmd['company_id']));assert absent['status']==404;case_update(which,rejected_document_absent=absent)
   b.rep['status']='PASS_HTTP_RACE_CASE_CLEANED'if cleanup_ok else'HOLD_HTTP_RACE_RECONCILE';b.save()
  case_update(which,all_owned_browser_resources_closed=True)
 except BaseException as e:
  case_update(which,error_type=type(e).__name__,error=str(e)[:2200],traceback=traceback.format_exc()[-3500:]);DECIDED.set()
save();threads=[threading.Thread(target=worker,args=(k,),name='supplier-http-race-'+k)for k in('a','b')]
for thread in threads:thread.start()
try:
 PREPARED.wait();assert snapshot()==BEFORE;update('status','TWO_PREVIEWS_READY_POSTS_RELEASED')
 OBSERVED.wait();cases=report['cases'];assert len(cases)==2
 winners=[k for k,v in cases.items()if v['result']['status']==201];losers=[k for k,v in cases.items()if v['result']['status']in(400,409,422)];assert len(winners)==len(losers)==1
 assert len({v['proxy_url']for v in cases.values()})==2 and len({v['mutex_object']for v in cases.values()})==2
 start=max(v['client_request_started']for v in cases.values());end=min(v['client_request_finished']for v in cases.values());assert end>start,'No client.request overlap; do not claim race'
 during=snapshot();effects(BEFORE,during,{'1130':12000000,'1400':-12000000});assert during['journals']==98
 current=next(x for x in public('advances')['items']if x['source']==SOURCE['source']);assert current['remaining_minor']=='8000000'and current['refunded_minor']=='12000000'
 update('concurrent_observation',dict(winner=winners[0],loser=losers[0],client_request_overlap_seconds=end-start,one_journal_committed=True,snapshot=during,source_after_one_commit=current,limit='Overlap proves simultaneous actual client.request calls through two independent proxies; no PG lock-wait/server-handler trace is claimed.'))
 cleanup_ok=True
except BaseException as e:update('main_error',dict(type=type(e).__name__,message=str(e),traceback=traceback.format_exc()[-3500:]))
finally:
 DECIDED.set()
 for thread in threads:thread.join(timeout=55)
if any(t.is_alive()for t in threads):update('status','HOLD_UNFINISHED_BROWSER_THREADS');raise SystemExit(1)
if not cleanup_ok or any('error'in x for x in report['cases'].values()):update('status','HOLD_RECONCILE_NO_RETRY');raise SystemExit(1)
FINAL=snapshot();effects(BEFORE,FINAL,{});assert FINAL['journals']==99 and public('advances')==SOURCES and public('invoices',supplier_id=SUP)==INVOICES
winner=report['cases'][report['concurrent_observation']['winner']];assert public('detail',id=winner['prepared_command']['document_id'])['summary']['status']=='deleted'
update('final',FINAL);update('source_restored',True);update('status','PASS_BOUNDED_TWO_PROXY_ACTUAL_HTTP_CONCURRENT_REFUND');print(json.dumps(dict(status=report['status'],journals_before=97,journals_after=99,overlap_seconds=report['concurrent_observation']['client_request_overlap_seconds'],results={k:v['result']['status']for k,v in report['cases'].items()})))
