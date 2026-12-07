"""Postreview small HTTP delta: exact scope, direct read guard and signed labels."""
from candidate_app import factory
from readiness_rehearsal import OUT
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app import rekonsiliasi_bank_web
import json
v=json.loads((OUT/'candidate-browser-auth.private.json').read_text());case=json.loads((OUT/'browser-case.json').read_text());base='https://kas-bank-fixture.up.railway.app';path='/kas-bank/'+case['account']+'/rekonsiliasi'
c=TestClient(factory(writes=True),base_url=base,follow_redirects=False);c.cookies.set('lajur_session',v['token']);c.cookies.set('lajur_csrf',v['csrf']);checks={}
checks['put_matching_refused']=c.put(path+'/manual',data={}).status_code==503
checks['deep_prefix_matching_refused']=c.post('/kas-bank/extra/'+case['account']+'/rekonsiliasi/manual',data={}).status_code==503
rows=c.get(path+'/pilihan?sisi=jurnal').json()['rows'];checks['signed_journal_choice_and_ordinal']=any('Masuk'in x['label']for x in rows)and any('Keluar'in x['label']for x in rows)and all('baris'in x['label']for x in rows)
# Handler independently refuses write mode even when middleware is absent.
app=FastAPI();app.state.matching_writes=False;app.include_router(rekonsiliasi_bank_web.router);direct=TestClient(app,base_url=base);direct.cookies.update(c.cookies)
req=dict(company='00000000-0000-0000-0000-000000000001',csrf=v['csrf'],key='00000000-0000-0000-0000-000000000002',revision=0,tanggal=case['date'],arah='masuk',jumlah='1',referensi='DENIED',konfirmasi='rekening_koran_bank')
checks['direct_handler_read_mode_refused']=direct.post(path+'/manual',data=req,headers={'origin':base}).status_code==503
assert all(checks.values());report=dict(status='PASS_POSTREVIEW_HTTP_DELTA',checks=len(checks),details=checks);(OUT/'candidate-delta-result.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
