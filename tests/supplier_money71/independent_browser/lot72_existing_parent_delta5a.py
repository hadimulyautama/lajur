"""Existing KP-2026-9 only: update390 then delete1366. No create/retry/seed."""
import copy,hashlib,json,re,traceback
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import expect
from browser_runtime import Browser,FOLDER
from lot72_client import Client
from strict_origin71 import observe_requests,reconcile_requests,classify_blocked_browser_attempts
from independent_browser import lot72_parent_lifecycle_resume as h
assert hashlib.sha256(Path(h.__file__).read_bytes()).hexdigest()=='a1636926df0eeaddd4c00ad9f73fae043da136e4881865d0d60be2723de91df8'
# Only this QA oracle's expected registry changes in memory. No helper/app file is edited.
h.MODULE='5a6ad0adafa0355823a802d53e5cf75ccb94affc5e1c3fed6cfd5d9caf48e0e1'
SOURCE='e68a8e0aada7f1148cb3d73db56bc1100c7478728fa1a535455164062bc9ae5c';NAME='qa-independent-lot72-existing-parent-delta5a';out=FOLDER/'browser'/(NAME+'-summary.json');assert not out.exists()
old=json.loads((FOLDER/'browser/qa-independent-lot72-one-parent-resume-9980-summary.json').read_text());recovery=json.loads((FOLDER/'browser/qa-independent-lot72-one-parent-resume-9980-update409-readonly.json').read_text());doc='7b3ed117-2885-464a-8683-d445b6c3ac17';assert old['acks'][0]['document_id']==doc and len(old['acks'])==1 and recovery['state']['detail']['summary']['revision']==1 and not recovery['state']['update_status']['found']
runtime=json.loads((FOLDER/'HTTP-RUNTIME-LOT72-START.json').read_text());assert runtime['source_sha256']==SOURCE and runtime['module'][1]==h.MODULE and runtime['database']==h.DATABASE and runtime['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING'
report=dict(status='STARTED_EXISTING_PARENT_DELTA5A',parent=doc,source_sha256=SOURCE,module=h.MODULE,binary_sha256=runtime['binary_sha256'],acks=[],commands=[],create_reused_from='qa-independent-lot72-one-parent-resume-9980-summary.json',create_source='fa0727899d7598897dba7499130791cd9aa2cfa73aaf3d2e1c87d372678f7131',create_module='9980befa641a64e4e363319aee1c2eb94e39c92af87dad8fb739ab5dcf69f741',limitations=['Only update/delete are tested on5a; create remains9980 evidence','Chromium fixture, not Beta/WebKit or load/performance','No POST retry, no create, no seed, no private helper or financial SQL writes'])
def save():out.write_text(json.dumps(report,indent=2,default=str)+'\n')
def persist(ack,command):
 assert ack['document_id']==doc and ack['revision']==len(report['acks'])+2
 report['acks'].append(copy.deepcopy(ack));report['commands'].append(copy.deepcopy(command));save()
save()
try:
 c=Client();assert c.identity['module']==h.MODULE
 report['native_identity']=c.identity
 try:c.read_lot('request',id='09d86ad5-420f-4064-a458-4255ad8476ad');raise AssertionError('Old rejected update unexpectedly has receipt')
 except RuntimeError as e:assert 'no_data_found'in str(e)or'query returned no rows'in str(e)
 with Browser(NAME,390,module='lot72')as b:
  b.rep.update(api_get=[],browser_version=b.browser.version,source_sha256=SOURCE,financial_schema=h.MODULE);theme='existing-parent-delta5a';b.proxy.case.update(theme=theme,viewport_width=390);observe_requests(b.context,b.rep,390,theme);original=b.rpc.request
  def guarded(method,path,**kw):
   clean=urlsplit(path).path
   if method=='POST'and clean.startswith('/api/'):
    assert clean in(h.API+'/preview',h.API+'/apply')
    if clean.endswith('/apply'):
     body=json.loads(kw['content']);assert b.rep.get('armed_apply')==body and len(report['acks'])<2
     assert body['action']==('update','delete')[len(report['acks'])]and body['revision']==len(report['acks'])+1 and body['document_id']==doc
     assert body['request_id']not in {x['request_id']for x in old['commands']+report['commands']}and body['request_id']!='09d86ad5-420f-4064-a458-4255ad8476ad'
     b.rep['armed_apply']=None;b.rep['intents'][-1]['state']='BEFORE_SOLE_HTTP_TRANSPORT';b.save()
   return original(method,path,**kw)
  b.rpc.request=guarded
  def observed(response):
   u=urlsplit(response.url)
   if response.request.method=='GET'and u.path.startswith(h.API+'/'):
    body=response.json()
    if u.path.endswith('/bootstrap'):body={k:v for k,v in body.items()if k!='csrf_token'}|dict(csrf_present=bool(body.get('csrf_token')))
    b.rep['api_get'].append(dict(path=u.path,query=u.query,status=response.status,body=body));b.save()
  b.page.on('response',observed);b.login();b.goto(h.BASE+'/dokumen/'+doc);p=b.page;p.get_by_role('heading',name='KP-2026-9',exact=True).wait_for();p.get_by_role('heading',name='Riwayat perubahan',exact=True).wait_for()
  report['bootstrap']=h.latest_get(b,'/bootstrap');assert report['bootstrap']['actor_id']==c.identity['actor']and report['bootstrap']['company_id']==c.identity['company'];before_current=h.snapshot(b);h.unchanged_books(old['after_create'],before_current);assert h.normalized(before_current['stock'])==h.normalized(old['after_create']['stock']);detail=h.api_get(b,'/documents/'+doc);assert detail['summary']['revision']==1 and detail['summary']['status']=='active';lots=h.current_lots(b);report.update(before_delta=before_current,detail_before=detail);save();h.geometry(b,'existing-parent-mobile-detail')
  p.get_by_role('link',name='Ubah',exact=True).click();p.get_by_role('heading',name='Ubah konversi produk',exact=True).wait_for();assert p.get_by_label('Tanggal konversi',exact=True).get_attribute('readonly')is not None
  p.get_by_role('button',name='Hapus lot '+lots[h.LOT_B]['label'],exact=True).click();p.get_by_label('Jumlah dari lot '+lots[h.LOT_A]['label']+' (kg)',exact=True).fill('1');p.get_by_label('Alasan koreksi',exact=True).fill('QA delta5a parent sama: campuran A/B menjadi A1, nilai buku tetap');h.geometry(b,'update-mobile-preview')
  updated,cmd=h.submit(b,'Simpan Perubahan','update',600000,persist);after_update=h.snapshot(b);h.effects(old['before'],after_update,True);lot_update=h.current_lots(b);assert Decimal(lot_update[h.LOT_A]['available_quantity_base'])==Decimal(old['source_lots_before'][h.LOT_A]['available_quantity_base'])-1 and Decimal(lot_update[h.LOT_B]['available_quantity_base'])==Decimal(old['source_lots_before'][h.LOT_B]['available_quantity_base']);h.history(b,updated,2);h.geometry(b,'updated-mobile-detail');report.update(after_update=after_update,source_lots_after_update=lot_update);save()
  h.viewport(b,1366);p.get_by_role('link',name='Hapus',exact=True).click();p.get_by_label('Alasan hapus',exact=True).fill('QA membalik parent sendiri setelah koreksi5a lulus; histori utuh');h.geometry(b,'delete-desktop-preview');deleted,cmd=h.submit(b,'Hapus Konversi','delete',persist_ack=persist);h.history(b,deleted,3);final_detail=h.api_get(b,'/documents/'+doc);assert final_detail['summary']['status']=='deleted'and final_detail['summary']['revision']==3
  final=h.snapshot(b);h.effects(old['before'],final,False);final_lots=h.current_lots(b)
  for ident in(h.LOT_A,h.LOT_B):
   assert Decimal(final_lots[ident]['available_quantity_base'])==Decimal(old['source_lots_before'][ident]['available_quantity_base'])and final_lots[ident]['operational_cost_minor']==old['source_lots_before'][ident]['operational_cost_minor']
  assert [x['revision']for x in report['acks']]==[2,3]and len({x['request_id']for x in report['commands']})==2
  assert len([x for x in b.rep['http']if x['method']=='POST'and x['path']==h.API+'/apply'])==2
  p.wait_for_load_state('networkidle',timeout=5000);reconcile_requests(b.rep);classification=classify_blocked_browser_attempts(b.rep['external_requests']);assert not classification['unknown_or_application_event_indices'];assert not b.rep['page_errors']and not b.rep['blocked_requests']and not b.rep['websockets']
  report.update(status='PASS_EXISTING_PARENT_UPDATE390_DELETE1366_DELTA5A_BASELINE78_RESTORED',final=final,final_detail=final_detail,source_lots_final=final_lots,request_reconciliation=b.rep['request_reconciliation'],blocked_browser_classification=classification,browser_version=b.browser.version);b.rep['status']=report['status'];b.event('Existing parent delta PASS; original pre-create baseline78 restored',parent=doc,unique_delta_acks=2,create_reused=True);save()
 report['all_owned_browser_resources_closed']=True;report['slot_released']=True;save();print(json.dumps(dict(status=report['status'],parent=doc,journals=report['final']['journals'])))
except BaseException as e:report.update(status='STOP_EXISTING_PARENT_RECONCILE_NO_RETRY',error_type=type(e).__name__,error=str(e)[:2200],traceback=traceback.format_exc()[-3000:]);save();raise
