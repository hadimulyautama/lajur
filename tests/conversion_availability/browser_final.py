"""Only the responsive CSS delta; reuse previous functional/backend evidence."""
from pathlib import Path
import json,time
W=Path(__file__).resolve().parents[2];source=Path(__file__).with_name('browser.py');defs=source.read_text().split("report=dict(status='STARTED'")[0];exec(compile(defs,str(source),'exec'),globals())
R=json.loads((W/'docs/qa/direct_return74/HTTP-AVAILABILITY-FINAL.json').read_text());out=Q/'BROWSER-CANDIDATE-FINAL.json';assert not out.exists();result=dict(status='STARTED_RESPONSIVE_DELTA',source_sha256=R['source_sha256'],cases=[],backend_retested=False,dated_picker_via_real_api=True)
for width in [390,1366]:
 with Browser('CANDIDATE-FINAL-'+str(width),width,'b')as b:
  b.login();p=b.page;b.goto('/manufaktur/konversi/baru');p.get_by_role('combobox',name='Gudang',exact=True).click();p.get_by_role('option',name='QA-SIAP · Gudang stok siap',exact=True).click();p.get_by_role('combobox',name='Produk dan formula',exact=True).click();p.get_by_role('option',name='QA-SIAP-PK · Beras PK pembanding stok siap',exact=True).click()
  expect(p.locator('.conversion-stock-readiness').first.get_by_text('10.000,025 kg',exact=True)).to_be_visible();p.get_by_label('Jumlah bahan 1 (kg)',exact=True).fill('10000');p.get_by_label('Jumlah bahan 2 (g)',exact=True).fill('0.001')
  expect(p.locator('.conversion-stock-readiness').get_by_text('10.000,000001 kg',exact=True)).to_have_count(2)
  first=p.locator('.lot-allocation').first
  with p.expect_response(lambda r:r.request.method=='GET'and urlsplit(r.url).path==BASE+'/available-lots')as response:first.get_by_role('combobox',name='Lot bahan',exact=True).click()
  assert response.value.status==200;assert response.value.json()['pagination']['total']==26
  assert 'date='+seed['day']in response.value.url
  p.get_by_role('option').first.click();first.get_by_role('button',name='Tambah lot',exact=False).click();expect(first.get_by_text('Saldo saat lot dipilih',exact=True)).to_be_visible()
  metrics=p.locator('.conversion-stock-readiness dd').evaluate_all('(nodes)=>nodes.map(n=>({text:n.textContent,height:n.getBoundingClientRect().height,font:parseFloat(getComputedStyle(n).fontSize),whiteSpace:getComputedStyle(n).whiteSpace}))')
  assert all(x['height']<=x['font']*1.75 for x in metrics),metrics
  assert not p.evaluate('document.documentElement.scrollWidth>innerWidth');p.locator('.conversion-stock-readiness').first.screenshot(path=str(b.out/'summary.png'))
  p.once('dialog',lambda dialog:dialog.accept());p.get_by_role('button',name='Batal',exact=True).click();p.wait_for_url(m.ORIGIN+'/manufaktur/konversi');assert not b.rep['page_errors'];b.rep['status']='PASS_RESPONSIVE_NUMBERS_UNBROKEN';b.save()
  result['cases'].append(dict(width=width,metrics=metrics,numbers_single_line=True,horizontal_overflow=False))
result['status']='PASS_RESPONSIVE_DELTA_390_1366';out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
