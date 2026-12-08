"""Targeted full candidate composition + readiness tamper + read rollback QA."""
from candidate_app import factory,socket,strict_ready
from readiness_rehearsal import OUT,snap,setup
from fastapi.testclient import TestClient
from app import web,rekonsiliasi_bank as reader
from app.main import app as baseline_app
from psycopg import sql
from unittest.mock import patch
from uuid import uuid4
import json,secrets
checks=[]
def ok(v,label):
 if not v:raise AssertionError(label)
 checks.append(label)
def snapshot():
 with socket('postgres')as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');setup(c);v=snap(c,148);return v['tables'],v['sequences']
def health():
 try:strict_ready();return True
 except Exception:return False
def main():
 if(OUT/'candidate-integration-intent.json').exists():raise RuntimeError('Intent exists; inspect restoration before continuation')
 case=json.loads((OUT/'browser-case.json').read_text());account=case['account'];path='/kas-bank/'+account+'/rekonsiliasi';base='https://kas-bank-fixture.up.railway.app'
 app=factory(writes=True);clients={};auth={};roles={}
 with socket('postgres')as admin:
  for role in ('lajur_pilot_a','lajur_pilot_b'):
   actor,company=admin.execute('SELECT pengguna_id,perusahaan_id FROM lajur.prinsipal WHERE role_name=%s',(role,)).fetchone();token,csrf=secrets.token_urlsafe(36),secrets.token_urlsafe(36);admin.execute("INSERT INTO lajur.sesi VALUES(%s,%s,%s,%s,now()+interval '2hour')",(web._hash(token),actor,company,web._hash(csrf)));roles[role]=dict(actor=actor,company=company,token=token);c=TestClient(app,base_url=base,follow_redirects=False);c.cookies.set('lajur_session',token);c.cookies.set('lajur_csrf',csrf);clients[role]=c;auth[role]=dict(company=str(company),csrf=csrf)
  admin.commit();a,b=clients['lajur_pilot_a'],clients['lajur_pilot_b'];origin={'origin':base};before=snapshot();r=roles['lajur_pilot_a']
  (OUT/'candidate-integration-intent.json').write_text(json.dumps(dict(scope='candidate5434 only; metadata and current membership restored in finally',stage='START')))
  ok(a.get('/health').status_code==200,'candidate_strict_health')
  ok(not any('/rekonsiliasi'in getattr(x,'path','')for x in baseline_app.routes),'production_main_router_unchanged')
  ok(TestClient(app,base_url=base).get('/kas-bank').status_code==401,'full_app_anonymous_denied')
  ok(a.get('/kas-bank',headers={'host':'wrong.invalid'}).status_code==400,'baseline_host_middleware_retained')
  response=a.get('/kas-bank');ok(response.status_code==200 and path in response.text,'account_list_links_matching_record')
  ok(a.get(path).status_code==200 and 'CANDIDATE-SPLIT-1'in a.get(path).text,'matching_router_integrated')
  ok(a.get('/jurnal/'+case['journal']).status_code==200,'existing_canonical_journal_route_reachable')
  ok(b.get('/jurnal/'+case['journal']).status_code==404,'foreign_journal_hidden')
  ok(a.get('/akun/'+account+'/ubah').status_code==200,'existing_account_settings_read_form')
  ok('CANDIDATE-SPLIT-1'not in b.get(path).text,'tenant_b_matching_list_isolated')
  req=dict(auth['lajur_pilot_a'],key=str(uuid4()),revision=3,tanggal=case['date'],arah='masuk',jumlah='1',referensi='SHOULD-NOT-WRITE',deskripsi='',konfirmasi='rekening_koran_bank')
  for label,delta in [('foreign_csrf',dict(csrf='z'*48)),('nonascii_csrf',dict(csrf='é'*48)),('stale_company',dict(company=auth['lajur_pilot_b']['company']))]:
   ok(a.post(path+'/manual',data=dict(req,**delta),headers=origin).status_code in(403,409),'full_app_'+label)
  ok(a.post('/akun/baru',data={},headers=origin).status_code==503,'unrelated_business_post_closed')
  try:
   admin.execute("UPDATE lajur.keanggotaan SET peran='viewer'WHERE pengguna_id=%s AND perusahaan_id=%s",(r['actor'],r['company']));admin.commit()
   ok(health()and a.get(path+'/pilihan').status_code==403,'viewer_denied_independent_of_installation_readiness')
  finally:admin.execute("UPDATE lajur.keanggotaan SET peran='admin'WHERE pengguna_id=%s AND perusahaan_id=%s",(r['actor'],r['company']));admin.commit()
  original=reader.read;done=False
  def switch(*args,**kwargs):
   nonlocal done
   value=original(*args,**kwargs)
   if not done:admin.execute('UPDATE lajur.sesi SET perusahaan_id=NULL WHERE id_hash=%s',(web._hash(r['token']),));admin.commit();done=True
   return value
  try:
   with patch.object(reader,'read',switch):response=a.get(path)
   ok('Data belum dapat ditampilkan'in response.text and 'CANDIDATE-SPLIT-1'not in response.text,'full_app_stale_stream_discarded')
  finally:admin.execute('UPDATE lajur.sesi SET perusahaan_id=%s WHERE id_hash=%s',(r['company'],web._hash(r['token'])));admin.commit()
  # Read rollback uses the same successor contract, route guards and data.
  ro=TestClient(factory(writes=False),base_url=base,follow_redirects=False);ro.cookies.update(a.cookies)
  page=ro.get(path);ok(page.status_code==200 and 'Simpan bukti bank'not in page.text and 'Konfirmasi pencocokan'not in page.text,'rollback_reader_hides_mutation_controls')
  for action in ('manual','periksa','cocok','batal'):ok(ro.post(path+'/'+action,data=req,headers=origin).status_code==503,'rollback_blocks_'+action)
  ok(ro.get('/health').status_code==200 and ro.get('/jurnal/'+case['journal']).status_code==200,'rollback_reader_health_and_history_usable')
  # Exact semantic drift rejection; each mutation is on this clone and restored.
  cases=[('rls','ALTER TABLE lajur.kas_bank_baris_bank DISABLE ROW LEVEL SECURITY','ALTER TABLE lajur.kas_bank_baris_bank ENABLE ROW LEVEL SECURITY'),('force_rls','ALTER TABLE lajur.kas_bank_baris_bank NO FORCE ROW LEVEL SECURITY','ALTER TABLE lajur.kas_bank_baris_bank FORCE ROW LEVEL SECURITY'),('guard','ALTER TABLE lajur.rekening DISABLE TRIGGER kas_bank_jaga_induk7','ALTER TABLE lajur.rekening ENABLE TRIGGER kas_bank_jaga_induk7'),('rpc_acl','GRANT EXECUTE ON FUNCTION lajur.kas_bank_manual7(uuid,integer,jsonb)TO lajur_pilot_identity','REVOKE EXECUTE ON FUNCTION lajur.kas_bank_manual7(uuid,integer,jsonb)FROM lajur_pilot_identity'),('function_cost','ALTER FUNCTION lajur.kas_bank_manual7(uuid,integer,jsonb)COST 101','ALTER FUNCTION lajur.kas_bank_manual7(uuid,integer,jsonb)COST 100')]
  for label,mutate,restore in cases:
   try:
    admin.execute(mutate);admin.commit();ok(not health()and a.get('/health').status_code==503,'reject_drift_'+label)
   finally:admin.execute(restore);admin.commit()
   ok(health(),'restored_'+label)
  try:
   admin.execute('CREATE TABLE lajur.kas_bank_unexpected(id integer)');admin.commit();ok(not health(),'reject_unexpected_object')
  finally:admin.execute('DROP TABLE lajur.kas_bank_unexpected');admin.commit()
  trigger=admin.execute("SELECT t.tgname FROM pg_trigger t JOIN pg_constraint k ON k.oid=t.tgconstraint WHERE t.tgrelid='lajur.baris_jurnal'::regclass AND k.conrelid='lajur.kas_bank_alokasi'::regclass ORDER BY t.tgtype LIMIT 1").fetchone()[0]
  try:
   admin.execute(sql.SQL('ALTER TABLE lajur.baris_jurnal DISABLE TRIGGER {}').format(sql.Identifier(trigger)));admin.commit();ok(not health(),'reject_core_incoming_ri_trigger_drift')
  finally:admin.execute(sql.SQL('ALTER TABLE lajur.baris_jurnal ENABLE TRIGGER {}').format(sql.Identifier(trigger)));admin.commit()
  ok(health()and snapshot()==before,'all148_facts_4sequences_and_contract_restored')
  report=dict(status='PASS_CANDIDATE_COMPOSITION_READINESS_ROLLBACK',checks=len(checks),details=checks,full_ci=False,baseline_main_changed=False,shared_pins_changed=False,all148_tables_4seq_unchanged=True)
  (OUT/'candidate-integration-result.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items()if k!='details'}))
if __name__=='__main__':main()
