import json
from browser_runtime import FOLDER
from read_only import snapshot,public
out=FOLDER/'browser/qa-independent-mixed-invoice-inventory.json';assert not out.exists()
runtime=json.loads((FOLDER/'HTTP-RUNTIME-START.json').read_text());before=snapshot();assert before['journals']==99
suppliers=[];page=1
while True:
 v=public('suppliers',page=page,per_page=100);suppliers+=v['items']
 if not v['pagination']['more']:break
 page+=1;assert page<=10
rows=[];by_supplier=[];scopes=['direct_goods','receipt_invoice','asset_purchase']
for supplier in suppliers:
 items=[];page=1
 while True:
  v=public('invoices',supplier_id=supplier['value'],page=page,per_page=100);items+=v['items']
  if not v['pagination']['more']:break
  page+=1;assert page<=10
 positive={scope:[x for x in items if x['source']['scope']==scope and int(x['remaining_minor'])>0]for scope in scopes}
 by_supplier.append(dict(supplier=supplier,invoice_pages=page,all_invoices=items,positive_by_scope=positive,missing_scopes=[scope for scope in scopes if not positive[scope]],ready_all_three=all(positive.values())))
assert snapshot()==before
ready=[s for s in by_supplier if s['ready_all_three']]
r=dict(status='AVAILABLE_FOR_INTEGRATOR_DECISION_NO_POST'if ready else'NOT_TESTED_MIXED_INVOICE_MISSING_REQUIRED_SOURCES',runtime_source_sha256=runtime['source_sha256'],financial_schema=runtime['module'][1],database=runtime['database'],per_page=100,by_supplier=by_supplier,ready_suppliers=[s['supplier']for s in ready],journals_before=99,journals_after=99,financial_balances_unchanged=True,financial_commands=0,browser_started=False,note='Only genuine public71 suppliers/invoices read-only. No invoice/master/DP/source creation or changes. Source includes scope, document_id, version_id, revision; gross/paid/allocated/remaining/date/path retained as official metadata.')
out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(dict(status=r['status'],suppliers=[dict(supplier=s['supplier'],count=len(s['all_invoices']),positive_counts={k:len(v)for k,v in s['positive_by_scope'].items()},missing=s['missing_scopes'])for s in by_supplier],journals=99)))
