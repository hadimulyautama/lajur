"""Read/preview-only browser pass against actual lot72 runtime. No apply/cancel."""
import json,re,time,traceback
from urllib.parse import urlsplit
from playwright.sync_api import expect
from browser_runtime import Browser,FOLDER
BASE='/manufaktur/konversi';API='/api/v1/inventory/lot-conversions'
R=json.loads((FOLDER/'HTTP-RUNTIME-LOT72-START.json').read_text());assert R['source_sha256']=='f06053473e27d87b92c8339774c7bf8d494f13faaa6e922a3f73ea1bcec0e74b'and R['database']=='lajur_lot72_3a1cf21d19ea145f'and R['module'][1]=='6c41cdbdb4f33681a77713bc8cce4cb865c609a2fed5b1146c0ec9461d403698'
SOURCE=json.loads((FOLDER/'LOT72-ORACLE-CURRENT.json').read_text());PRODUCT='db2fc7c3-5fac-49c4-96f7-533ce5e63944';RAW='27dc89c8-fb83-4e41-b552-1696963cb99c';OUT=FOLDER/'browser/qa-independent-lot72-read-preview-bootstrapfix-final.json';assert not OUT.exists()
report=dict(status='STARTED_READ_PREVIEW_ONLY_LOT72',database=R['database'],schema=R['module'],source_sha256=R['source_sha256'],binary_sha256=R['binary_sha256'],viewports={},financial_writes=0,limitations=['Chromium fixture only; not hosted Beta or WebKit','No Simpan/apply or lifecycle is authorized in this pass','No PostgreSQL/private-function calls or other database connections'])
def save():OUT.write_text(json.dumps(report,indent=2,default=str)+'\n')
def ddmm(iso):return '-'.join(reversed(iso.split('-')))
def geometry(b,step):
 v=b.page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})');b.event('Layout '+step,geometry=v)
 if v['scroll']>v['width']:report.setdefault('findings',[]).append(dict(type='page-horizontal-overflow',width=b.width,step=step,geometry=v));save()
 return v

def latest(b,path):return next(x['body']for x in reversed(b.rep.get('api_get',[]))if x['path']==path and x['status']==200)
def choice_from_catalog(b,label,path,target):
 box=b.page.get_by_role('combobox',name=label,exact=False);box.click();b.page.get_by_role('option').first.wait_for();rows=latest(b,API+path)['items'];item=next(x for x in rows if x['value']==target);b.page.get_by_role('option').filter(has_text=item['label']).first.click();box.press('Tab');return item
save()
try:
 for width in (1366,390):
  with Browser('qa-independent-lot72-read-preview-bootstrapfix-'+str(width),width,module='lot72')as b:
   b.rep.update(browser_version=b.browser.version,source_sha256=R['source_sha256'],financial_schema=R['module'][1],api_get=[]);b.save()
   original=b.rpc.request
   def readonly(method,path,**kw):
    if method=='POST'and path.startswith('/api/'):
     assert urlsplit(path).path==API+'/preview','Read-only QA must never apply/cancel'
     command=json.loads(kw['content']);b.rep['intents'].append(dict(operation='readonly_preview',time=time.time(),command=command));b.save()
    return original(method,path,**kw)
   b.rpc.request=readonly
   def observed(response):
    u=urlsplit(response.url)
    if response.request.method=='GET'and u.path.startswith(API+'/'):
     try:
      body=response.json()
      if u.path.endswith('/bootstrap'):body={k:v for k,v in body.items()if k!='csrf_token'}|{'csrf_present':bool(body.get('csrf_token'))}
      b.rep['api_get'].append(dict(path=u.path,query=u.query,status=response.status,body=body));b.save()
     except Exception as error:b.rep.setdefault('api_capture_errors',[]).append(dict(path=u.path,error=str(error)[:400]))
   b.page.on('response',observed);b.login();b.goto(BASE);p=b.page;p.get_by_role('heading',name='Riwayat konversi',exact=True).wait_for();p.locator('.receiving-list .lot-document-button').first.wait_for()
   listing=latest(b,API+'/documents');b.event('PASS actual bootstrap/list',bootstrap=latest(b,API+'/bootstrap'),rows=listing);geometry(b,'list');p.screenshot(path=str(b.out/'list.png'),full_page=True)
   row=next(x for x in listing['items']if x['detail_path']==BASE+'/dokumen/'+x['document_id']and x['status']=='active')
   p.get_by_role('link').filter(has_text=row['number']).first.click();p.get_by_role('heading',name=row['number'],exact=True).wait_for();p.get_by_role('heading',name='Riwayat perubahan',exact=True).wait_for();detail=latest(b,API+'/documents/'+row['document_id']);facts=p.locator('dl.receiving-facts').first.inner_text();assert ddmm(detail['input']['date'])in facts
   b.event('PASS actual detail with display date',number=row['number'],status=detail['summary']['status'],input_iso=detail['input']['date'],facts=facts,visible_actions=p.locator('.receiving-actions').all_text_contents());geometry(b,'detail');p.screenshot(path=str(b.out/'detail.png'),full_page=True)
   p.get_by_role('button',name='← Kembali',exact=True).click();p.get_by_role('button',name='Tambah Konversi',exact=True).click();p.get_by_role('heading',name='Konversi produk berdasarkan lot',exact=True).wait_for();geometry(b,'new-empty');p.screenshot(path=str(b.out/'new-empty.png'),full_page=True)
   warehouse=choice_from_catalog(b,'Gudang','/warehouses',SOURCE['warehouse']);manufactured=choice_from_catalog(b,'Produk dan formula','/formulas',PRODUCT);p.get_by_text('Versi formula 2',exact=True).wait_for();formula=latest(b,API+'/formulas/'+PRODUCT);assert formula['revision']==2 and formula['product']['value']==PRODUCT
   material=p.get_by_label(re.compile(r'^Jumlah bahan 1 '));output=p.get_by_label(re.compile(r'^Hasil utama aktual'));side=p.get_by_label('Jumlah hasil samping 1',exact=True);book=p.get_by_label('Nilai pembukuan hasil samping 1 (Rp)',exact=True)
   planned=dict(material=material.input_value(),output=output.input_value(),side=side.input_value(),side_book=book.input_value());assert formula['materials'][0]['product']['value']==RAW
   if formula['materials'][0]['quantity']is None:assert planned['material']==''
   if formula['output']['quantity']is None:assert planned['output']==''
   assert planned['side']==''and planned['side_book']=='';b.event('PASS nullable planned fields remain blank',formula=formula,initial_fields=planned)
   material.fill('1');output.fill('0.67');side.fill('0');book.fill('0');p.get_by_label('Referensi',exact=True).fill('QA baca pratinjau A0.5 B0.5 hasil0.67 tanpa posting')
   picker=p.get_by_role('combobox',name='Lot bahan',exact=True);picker.click();p.get_by_role('option').first.wait_for();lots=latest(b,API+'/lots')['items'];chosen=[]
   for order_key in ('purchase_a','purchase_b'):
    lot=next(x for x in lots if x['origin']['document_id']==SOURCE['ids'][order_key]and float(x['available_quantity_base'])>=0.5);chosen.append(lot)
    picker=p.get_by_role('combobox',name='Lot bahan',exact=True);picker.click();opt=p.get_by_role('option').filter(has_text=lot['label']).first;opt.wait_for();option_text=opt.inner_text();assert ddmm(lot['origin']['document_date'])in option_text and lot['origin']['document_date']not in option_text;opt.click();p.get_by_role('button',name=re.compile('Tambah lot')).click();p.get_by_label('Jumlah dari lot '+lot['label']+' (kg)',exact=True).fill('0.5')
    row_dom=p.locator('li.lot-allocation-row').filter(has_text=lot['label']);metadata=row_dom.locator('dl.lot-metadata').inner_text();assert ddmm(lot['origin']['document_date'])in metadata and ddmm(lot['origin']['stock_recognized_on'])in metadata;assert lot['origin']['document_date']not in metadata;b.event('PASS lot origin ISO preserved and DD-MM visible',lot=lot,option_text=option_text,visible_metadata=metadata)
   operational=p.get_by_role('checkbox',name='Tetapkan alokasi biaya batch produksi per hasil',exact=True);assert not operational.is_checked()
   p.get_by_label('Dasar nilai pembukuan hasil samping',exact=True).fill('QA hasil samping aktual tidak ada; jumlah dan nilai pembukuan nol eksplisit')
   # Preview may POST, but the guard above refuses apply/cancel before transport.
   save_button=p.get_by_role('button',name='Simpan Konversi',exact=True)
   expect(save_button).to_be_enabled(timeout=30000)
   rpc=[json.loads(x)for x in(b.out/'rpc.jsonl').read_text().splitlines()];preview=next(x for x in reversed(rpc)if x['path']==API+'/preview'and x['phase']=='HTTP_OBSERVED'and x['status']==200);cmd=preview['request_body'];pv=preview['response'];assert cmd['input']['manufactured_product_id']==PRODUCT and cmd['input']['formula_revision']==2
   assert cmd['input']['output']['quantity']=='0.67'and [x['quantity_base']for x in cmd['input']['materials'][0]['lots']]==['0.5','0.5'];assert cmd['input']['byproducts'][0]['quantity']=='0'and cmd['input']['byproducts'][0]['book_value_minor']=='0'and cmd['input']['operational_allocation']is None
   assert pv['blockers']==[]and sum(int(x['debit_minor'])for x in pv['journal'])==sum(int(x['credit_minor'])for x in pv['journal']);b.event('PASS prepare lifecycle preview; no Simpan',preview=pv,command=cmd,date_input_iso=p.get_by_label('Tanggal konversi',exact=True).input_value(),save_enabled=save_button.is_enabled());geometry(b,'preview');p.screenshot(path=str(b.out/'preview.png'),full_page=True)
   p.once('dialog',lambda d:d.accept());p.get_by_role('button',name='Batal',exact=True).click();p.get_by_role('heading',name='Riwayat konversi',exact=True).wait_for();b.event('Batal returned to list without apply')
   assert not any(x['method']=='POST'and x['path'].startswith('/api/')and x['path']!=API+'/preview'for x in b.rep['http'])
   assert not b.rep['page_errors']and not b.rep['blocked_requests']and not b.rep['external_requests'];b.rep['status']='PASS_LOT72_ACTUAL_READ_PREVIEW_ONLY';b.save();report['viewports'][str(width)]=dict(browser=b.browser.version,list_count=listing['pagination']['total'],detail_document=row['document_id'],planned_fields=planned,warehouse=warehouse,formula=formula,selected_lots=chosen,prepared_command=cmd,preview=pv,post_apply_count=0,limitations=report['limitations']);save()
  report['viewports'][str(width)]['all_owned_browser_resources_closed']=True;save()
 report['status']='PASS_LOT72_READ_PREVIEW_1366_390_ACTUAL_API';save();print(json.dumps(dict(status=report['status'],financial_writes=0,widths=[1366,390])))
except BaseException as error:
 report.update(status='STOP_LOT72_READ_PREVIEW_NO_APPLY',error_type=type(error).__name__,error=str(error)[:2300],traceback=traceback.format_exc()[-3500:]);save();print(json.dumps(dict(status=report['status'],error=report['error'])));raise
