import json,re
from browser_runtime import Browser,FOLDER
from read_only import public,snapshot
BASE='/pembelian/penyelesaian/uangsupplier'
a=json.loads((FOLDER/'browser/qa-independent-financial-390/receipt.json').read_text());assert a['status']=='PASS_BROWSER_FINANCIAL_LIFECYCLE';owned=a['owned_documents']
with Browser('qa-independent-tenant-b-390',390,'b')as b:
 b.rep['browser_version']=b.browser.version;b.save();before=snapshot('b');b.login();b.goto(BASE)
 b.page.get_by_role('heading',name='Pembayaran & pengembalian DP',exact=True).wait_for()
 docs=public('documents','b');assert not set(owned)&{x['document_id']for x in docs['items']};b.event('Tenant B own public list excludes A documents',list_total=docs['pagination']['total'])
 for doc in owned:
  b.goto(BASE+'/dokumen/'+doc);b.page.get_by_role('alert').wait_for();b.event('Foreign document held in normal browser',document=doc,alert=b.page.get_by_role('alert').inner_text())
  assert b.page.get_by_role('link',name='Ubah',exact=True).count()==0 and b.page.get_by_role('link',name='Hapus',exact=True).count()==0
  assert any(x['path']=='/api/v1/purchasing/supplier-money/documents/'+doc and x['status'] in (403,404)for x in b.rep['http'])
 assert snapshot('b')==before
 old=json.loads((FOLDER/'browser/qa-independent-baseline.json').read_text())['tenant_b'];assert before==old
 assert not any(x['method']=='POST'and x['path'].startswith('/api/')for x in b.rep['http'])
 b.rep['status']='PASS_BROWSER_TENANT_B_ISOLATION_READ_ONLY';b.event('Tenant B ledger unchanged across both A lifecycles and B read-only navigation')
with Browser('qa-independent-layout-readonly-1366',1366)as b:
 b.login();b.goto(BASE);b.page.get_by_role('heading',name='Pembayaran & pengembalian DP',exact=True).wait_for()
 for label,path in [('list',BASE),('detail',BASE+'/dokumen/'+owned[0])]:
  if label=='detail':b.goto(path);b.page.get_by_role('heading',name=re.compile('RDP-')).wait_for()
  geometry=b.page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})');assert geometry['scroll']<=geometry['width'];b.event('No page horizontal overflow '+label,geometry=geometry);b.page.screenshot(path=str(b.out/(label+'.png')),full_page=True)
 assert not any(x['method']=='POST'and x['path'].startswith('/api/')for x in b.rep['http'])
 b.rep['status']='PASS_READ_ONLY_DESKTOP_LIST_DETAIL';b.save()
with Browser('qa-independent-layout-readonly-390',390)as b:
 b.login();b.goto(BASE);b.page.get_by_role('heading',name='Pembayaran & pengembalian DP',exact=True).wait_for()
 for label,path in [('list',BASE),('detail',BASE+'/dokumen/'+owned[0])]:
  if label=='detail':b.goto(path);b.page.get_by_role('heading',name=re.compile('RDP-')).wait_for()
  geometry=b.page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})');assert geometry['scroll']<=geometry['width'];b.event('No page horizontal overflow '+label,geometry=geometry);b.page.screenshot(path=str(b.out/(label+'.png')),full_page=True)
 assert not any(x['method']=='POST'and x['path'].startswith('/api/')for x in b.rep['http'])
 b.rep['status']='PASS_READ_ONLY_MOBILE_LIST_DETAIL';b.save()
