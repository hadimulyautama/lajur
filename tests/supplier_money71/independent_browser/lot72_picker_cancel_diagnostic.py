"""Read-only picker diagnosis after proven zero-apply stopped lifecycle."""
import json,time,traceback
from urllib.parse import urlsplit
from browser_runtime import Browser,FOLDER
from independent_browser.lot72_parent_lifecycle_prepared import BASE,API,MAIN,WAREHOUSE,choose_id,snapshot
name='qa-independent-lot72-picker-cancel-diagnostic-9980';out=FOLDER/'browser'/(name+'-summary.json');assert not out.exists();r=dict(status='STARTED_READONLY_DIAGNOSTIC',apply_allowed=False)
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
save()
try:
 with Browser(name,1366,module='lot72')as b:
  b.rep['api_get']=[];b.rep['browser_version']=b.browser.version;original=b.rpc.request
  def readonly(method,path,**kw):
   if method=='POST'and path.startswith('/api/'):assert urlsplit(path).path==API+'/preview','Never apply/cancel in diagnostic'
   return original(method,path,**kw)
  b.rpc.request=readonly
  def observed(response):
   u=urlsplit(response.url)
   if response.request.method=='GET'and u.path.startswith(API+'/'):
    body=response.json()
    if u.path.endswith('/bootstrap'):body={k:v for k,v in body.items()if k!='csrf_token'}
    b.rep['api_get'].append(dict(path=u.path,query=u.query,status=response.status,body=body,time=time.time()));b.save()
  b.page.on('response',observed);b.login();b.goto(BASE);p=b.page;p.get_by_role('heading',name='Riwayat konversi',exact=True).wait_for();before=snapshot(b)
  p.get_by_role('button',name='Tambah Konversi',exact=True).click();choose_id(b,'Gudang','/warehouses',WAREHOUSE);choose_id(b,'Produk dan formula','/formulas',MAIN);p.get_by_text('Versi formula 2',exact=True).wait_for();b.event('First new form selected formula2')
  p.once('dialog',lambda d:d.accept());p.get_by_role('button',name='Batal',exact=True).click();p.get_by_role('heading',name='Riwayat konversi',exact=True).wait_for();p.get_by_role('button',name='Tambah Konversi',exact=True).click();choose_id(b,'Gudang','/warehouses',WAREHOUSE)
  mark=len(b.rep['api_get']);picker=p.get_by_role('combobox',name='Produk dan formula',exact=True);picker.click()
  try:p.get_by_role('option').first.wait_for(timeout=7000);r['second_empty_query_options']=p.get_by_role('option').all_text_contents();r['second_empty_query_pass']=True
  except Exception as e:r['second_empty_query_pass']=False;r['second_empty_query_error']=str(e)[:1000]
  r['second_empty_query_dom']=picker.locator('xpath=ancestor::div[contains(@class,"lajur-search-select")]').inner_text();r['second_gets']=b.rep['api_get'][mark:];p.screenshot(path=str(b.out/'second-empty-query.png'),full_page=True)
  if not r['second_empty_query_pass']:
   picker.fill('QA72');p.get_by_role('option').first.wait_for(timeout=10000);r['typed_search_recovery_options']=p.get_by_role('option').all_text_contents();r['typed_search_gets']=b.rep['api_get'][mark:];p.screenshot(path=str(b.out/'typed-search.png'),full_page=True)
  r['after']=snapshot(b);r['before']=before;assert r['after']==before
  assert not any(x['method']=='POST'and urlsplit(x['path']).path in(API+'/apply',API+'/cancel')for x in b.rep['http']);b.rep['status']='PASS_READONLY_PICKER_DIAGNOSTIC_NO_WRITE';b.save();r['browser_version']=b.browser.version;r['status']='READONLY_DIAGNOSTIC_COMPLETE';save()
 r['all_owned_browser_resources_closed']=True;save();print(json.dumps({k:r[k]for k in('status','second_empty_query_pass','all_owned_browser_resources_closed')}))
except BaseException as e:r.update(status='STOP_READONLY_DIAGNOSTIC_NO_APPLY',error_type=type(e).__name__,error=str(e)[:2000],traceback=traceback.format_exc()[-2500:]);save();raise
