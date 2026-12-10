"""Final normal-UI read proof; all business/API POSTs forbidden. No writer retry."""
import json,re
from pathlib import Path
from urllib.parse import urlsplit
from browser_runtime import Browser,FOLDER
from strict_origin71 import observe_requests,reconcile_requests,classify_blocked_browser_attempts
DOC='7b3ed117-2885-464a-8683-d445b6c3ac17';API='/api/v1/inventory/lot-conversions';BASE='/manufaktur/konversi'
SOURCE='e68a8e0aada7f1148cb3d73db56bc1100c7478728fa1a535455164062bc9ae5c'
out=FOLDER/'browser/qa-final-lot72-readonly-5a-reconnect-summary.json';assert not out.exists()
old=json.loads((FOLDER/'browser/qa-independent-lot72-existing-parent-delta5a/receipt.json').read_text());state=json.loads((FOLDER/'browser/qa-independent-lot72-existing-parent-delta5a-reconciliation-readonly.json').read_text())
# Keep the raw historical strict FAIL. Validate every observed response by its
# actual transport ID, and report unobserved reads as unobserved (not cancelled).
origins={x['transport_id']:x for x in old['http']};completed=[];unobserved=[]
for e in old['browser_requests']:
 if 'status'in e:
  x=origins[e['transport_id']];assert(x['method'],x['url_sha256'],x['status'])==(e['method'],e['url_sha256'],e['status']);completed.append(e)
 else:
  assert e['method']=='GET'and e['path']==API+'/documents/'+DOC+'/history',e
  unobserved.append(e)
posts=[x for x in old['http']if x['method']=='POST'and x['path']==API+'/apply'];assert len(posts)==2 and all(x['status']==201 for x in posts)
assert all(any(e.get('transport_id')==p['transport_id']and e['status']==201 for e in completed)for p in posts)
runtime=json.loads((FOLDER/'HTTP-RUNTIME-LOT72-START.json').read_text());assert runtime['source_sha256']==SOURCE
report=dict(status='STARTED_FINAL_READONLY_UI',source=SOURCE,old_transport=dict(raw_fail_preserved=True,completed_responses_matched=len(completed),financial_posts_matched=2,unobserved_history_reads=unobserved,limit='No retroactive cancellation or response claim for unobserved reads'),widths={},business_writes=0)
def save():out.write_text(json.dumps(report,indent=2,default=str)+'\n')
save()
for width in(390,1366):
 with Browser('qa-final-lot72-readonly-5a-reconnect-'+str(width),width,module='lot72')as b:
  b.proxy.case.update(theme='final-readonly');observe_requests(b.context,b.rep,width,'final-readonly');original=b.rpc.request
  def guard(method,path,**kw):
   if method=='POST':assert urlsplit(path).path in('/login','/perusahaan'),'Every business/API POST is forbidden in final read proof'
   return original(method,path,**kw)
  b.rpc.request=guard;b.login();b.goto(BASE+'/dokumen/'+DOC);p=b.page
  p.get_by_role('heading',name='KP-2026-9',exact=True).wait_for();p.get_by_text('Versi 3 · Dihapus',exact=True).wait_for()
  assert p.get_by_role('link',name='Ubah',exact=True).count()==0 and p.get_by_role('link',name='Hapus',exact=True).count()==0
  assert p.locator('.receiving-history strong').filter(has_text=re.compile(r'^Versi [123] ·')).count()==3
  geo=p.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})');assert geo['scroll']<=geo['width']
  p.wait_for_load_state('networkidle',timeout=10000)
  p.screenshot(path=str(b.out/'deleted-detail.png'),full_page=True)
  reconcile_requests(b.rep);blocked=classify_blocked_browser_attempts(b.rep['external_requests']);assert not blocked['unknown_or_application_event_indices']
  assert not b.rep['page_errors']and not b.rep['blocked_requests']and not b.rep['websockets']
  assert not any(e['method']=='POST'and e['path'].startswith('/api/')for e in b.rep['http'])
  b.rep['status']='PASS_FINAL_READONLY_DELETED_DETAIL_HISTORY';b.save();report['widths'][str(width)]=dict(status=b.rep['status'],geometry=geo,browser=b.browser.version,request_reconciliation=b.rep['request_reconciliation'],classification=blocked);save()
 assert b.rep['all_owned_browser_resources_closed']
 report['widths'][str(width)]['all_owned_browser_resources_closed']=True;save()
report['status']='PASS_FINAL_UI_READONLY_390_1366_NO_BUSINESS_POST';save();print(report['status'])
