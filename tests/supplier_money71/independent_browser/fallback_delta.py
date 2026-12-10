import json
from browser_runtime import Browser,FOLDER
from read_only import snapshot
f=FOLDER/'browser/qa-independent-label-delta-final.json';r=json.loads(f.read_text());items=[x for x in r['legacy_fallback_read71_verified']if x['source']['scope']=='asset_purchase'];before=snapshot();observed=[]
with Browser('qa-independent-fallback-asset-readonly',1366)as b:
 b.rep.update(source_sha256=r['source_sha256'],financial_schema=r['financial_schema']);b.login()
 for v in items:
  resp=b.goto(v['source_path']);assert resp.status==200;assert v['number']in b.page.inner_text('body');b.event('PASS old asset DP without DP70 opens valid parent',number=v['number'],path=v['source_path'],http_status=resp.status);observed.append({'number':v['number'],'path':v['source_path'],'status':200})
 assert not any(x['method']=='POST'and x['path'].startswith('/api/')for x in b.rep['http']);assert snapshot()==before and before['journals']==92;b.rep['status']='PASS_ASSET_FALLBACK_PARENT_READONLY';b.save()
r['asset_fallback_browser']=observed;r['legacy_fallback_browser']='Legacy read71 number/path verified; browser GET not attempted because /pembelian-aset/{id} is outside closed transport';f.write_text(json.dumps(r,indent=2)+'\n');print('PASS two fallback asset parent GETs; 92 journals unchanged')
