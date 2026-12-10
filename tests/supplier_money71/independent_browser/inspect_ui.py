from browser_runtime import Browser
with Browser('qa-independent-initial-read',1366) as b:
 b.login();b.goto('/pembelian/penyelesaian/uangsupplier')
 p=b.page;p.get_by_role('link',name='Terima sisa DP',exact=True).click()
 p.get_by_role('heading',name='Catat pengembalian sisa DP',exact=True).wait_for()
 p.get_by_role('combobox',name='DP sumber').click();p.get_by_role('option').first.wait_for()
 b.event('Refund source choices',options=p.get_by_role('option').all_text_contents())
 p.get_by_role('combobox',name='Rekening penerimaan').click();p.get_by_role('option').first.wait_for()
 b.event('Cash choices',options=p.get_by_role('option').all_text_contents())
 b.rep['status']='PASS_READ_ONLY_DISCOVERY';b.save()
