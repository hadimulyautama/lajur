import json
from playwright.sync_api import expect
from browser_runtime import Browser,FOLDER
from read_only import snapshot,public
BASE='/pembelian/penyelesaian/uangsupplier'
source='8f18892f27659a42ae9b9e15919dea5583f791060e211db77ace67f2f8c446cd';schema='ab8a506330ab79a1482a0e2e6d67606b381cd87318522f595cf0d9894a237062'
runtime=json.loads((FOLDER/'HTTP-RUNTIME-START.json').read_text());assert runtime['source_sha256']==source and runtime['module'][1]==schema
before=snapshot();assert before['journals']==92
adv=public('advances')['items'];dp=next(v for v in adv if v['number']=='UMP-2026-000001');assert dp['source_path'].startswith('/pembelian/penyelesaian/dp/dokumen/')
legacy=[v for v in adv if v['source']['scope']in('asset_purchase','legacy_acquisition')and not v['source_path'].startswith('/pembelian/penyelesaian/dp/')]
for v in legacy:
 assert v['source_path'].startswith('/pembelian-aset/')and v['source_path'].endswith(v['source']['owner_document_id'])
for width in (1366,390):
 with Browser('qa-independent-label-delta-'+str(width),width)as b:
  b.rep.update(source_sha256=source,financial_schema=schema,browser_version=b.browser.version);b.save();b.login();b.goto(BASE);b.page.get_by_role('link',name='Terima sisa DP',exact=True).click();p=b.page
  pick=p.get_by_role('combobox',name='DP sumber');pick.click();pick.fill(dp['number']);p.get_by_role('option').filter(has_text=dp['number']).first.click();pick.press('Tab');assert pick.input_value()==dp['number']
  cash=p.get_by_role('combobox',name='Rekening penerimaan');cash.click();cash.fill('1130');p.get_by_role('option').filter(has_text='1130').first.click();cash.press('Tab')
  p.get_by_label('Jumlah yang diterima (Rp)',exact=True).fill('1000');btn=p.get_by_role('button',name='Simpan Refund',exact=True);expect(btn).to_be_enabled()
  assert pick.input_value()==dp['number'];impact=p.locator('section[aria-label="Dampak sebelum Simpan"]');expect(impact.get_by_text(dp['number'],exact=True)).to_be_visible()
  b.event('PASS DP number unchanged after preview',picker=pick.input_value(),impact=impact.inner_text(),source_path=dp['source_path']);p.screenshot(path=str(b.out/'preview-number.png'),full_page=True)
  p.once('dialog',lambda d:d.accept());p.get_by_role('button',name='Batal',exact=True).click();p.get_by_role('link',name='Terima sisa DP',exact=True).wait_for();assert snapshot()==before
  b.event('PASS Cancel no financial write')
  b.goto(dp['source_path']);p.get_by_role('heading',name='Riwayat perubahan & jurnal',exact=True).wait_for();assert p.get_by_text('DP Pembelian · '+dp['number'],exact=True).is_visible();b.event('PASS public DP source_path opens exact DP70 detail',path=dp['source_path'],document_number=dp['number']);p.screenshot(path=str(b.out/'dp70-detail.png'),full_page=True)
  assert any(x['path'].startswith('/api/v1/purchasing/advances/documents/')and x['status']==200 for x in b.rep['http'])
  assert not any(x['method']=='POST'and x['path'].startswith('/api/')and not x['path'].endswith('/preview')for x in b.rep['http'])
  assert not b.rep['page_errors']and not b.rep['external_requests']and not b.rep['blocked_requests'];assert snapshot()==before
  b.rep['status']='PASS_DP_SOURCE_NUMBER_AND_LINK_DELTA_READ_PREVIEW_ONLY';b.save()
after=snapshot();assert after==before
report=dict(status='PASS_INDEPENDENT_DP_LABEL_PATH_DELTA',source_sha256=source,financial_schema=schema,database=runtime['database'],viewports=[1366,390],browser='Chromium',journals_before=92,journals_after=92,balances_unchanged=True,chosen_source=dp,legacy_fallback_read71_verified=legacy,legacy_fallback_browser='Not navigated: zero-saldo asset source plus legacy path outside closed transport; public reader number/path checked only',no_commands=True,no_lifecycle_repeat=True,owned_browser_resources_closed=True)
(FOLDER/'browser/qa-independent-label-delta-final.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'status':report['status'],'fallback_sources':len(legacy),'journals':92}))
