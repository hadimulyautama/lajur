import json
from browser_runtime import FOLDER
from read_only import snapshot,public
out=FOLDER/'browser/qa-independent-asset-refund-availability.json';assert not out.exists()
runtime=json.loads((FOLDER/'HTTP-RUNTIME-START.json').read_text());assert runtime['source_sha256']=='8f18892f27659a42ae9b9e15919dea5583f791060e211db77ace67f2f8c446cd'and runtime['module'][1]=='ab8a506330ab79a1482a0e2e6d67606b381cd87318522f595cf0d9894a237062'
before=snapshot();assert before['journals']==92
rows=[];page=1
while True:
 v=public('advances',page=page);rows+=v['items']
 if not v['pagination']['more']:break
 page+=1;assert page<=10
assets=[x for x in rows if x['source']['scope']=='asset_purchase'];usable=[x for x in assets if int(x['remaining_minor'])>0]
assert snapshot()==before
r=dict(status='AVAILABLE_REQUIRES_BROWSER_QA'if usable else'NOT_TESTED_NO_UNALLOCATED_ASSET_DP_SOURCE',source_sha256=runtime['source_sha256'],financial_schema=runtime['module'][1],database=runtime['database'],source_pages=page,asset_sources=assets,positive_remaining_sources=usable,journals_before=92,journals_after=92,financial_balances_unchanged=True,browser_started=False,financial_commands=0,note='Existing asset_purchase DP sources read using genuine app role READ ONLY. No source created/changed; legacy_acquisition does not substitute for asset_purchase.')
out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(dict(status=r['status'],asset_sources=len(assets),positive_remaining=len(usable),journals=92)))
