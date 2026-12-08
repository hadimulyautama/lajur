"""Actual ASGI+PG18.7 synthetic two-tenant boundary and financial integrity QA."""
from http_fixture import factory,socket
import sys,json,hashlib,secrets,os
from pathlib import Path
from uuid import uuid4
from html.parser import HTMLParser
from unittest.mock import patch
from contextlib import contextmanager
sys.path.insert(0,'/candidate/rebuild/qa/kas-bank-des7')
from pg59_fixture import OUT,connect
from reader_pg59 import all_old
from fastapi.testclient import TestClient
from app import web,rekonsiliasi_bank as reader,rekonsiliasi_bank_api as api

checks=[]
def ok(v,label):
 if not v:raise AssertionError(label)
 checks.append(label)
class Inputs(HTMLParser):
 def __init__(self,text):super().__init__();self.fields={};self.feed(text)
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='input'and'name'in a:self.fields[a['name']]=a.get('value','')
def main():
 if (OUT/'http-result.json').exists():raise RuntimeError('Receipt exists; inspect before repeat')
 app=factory();base='https://kas-bank-fixture.up.railway.app';path='/kas-bank/1130/rekonsiliasi';origin={'origin':base}
 with connect()as admin:
  actors={r[0]:r[1:]for r in admin.execute("SELECT role_name,pengguna_id,perusahaan_id FROM lajur.prinsipal WHERE role_name IN('lajur_pilot_a','lajur_pilot_b')")}
  clients={};credentials={}
  for role,(actor,company)in actors.items():
   token,csrf=secrets.token_urlsafe(36),secrets.token_urlsafe(36)
   admin.execute("INSERT INTO lajur.sesi VALUES(%s,%s,%s,%s,now()+interval '1hour')",(web._hash(token),actor,company,web._hash(csrf)))
   c=TestClient(app,base_url=base,follow_redirects=False);c.cookies.set('lajur_session',token);c.cookies.set('lajur_csrf',csrf);clients[role]=c;credentials[role]=dict(company=str(company),csrf=csrf)
  a,b=clients['lajur_pilot_a'],clients['lajur_pilot_b'];auth=credentials['lajur_pilot_a'];company=actors['lajur_pilot_a'][1]
  def revision(role='lajur_pilot_a'):
   with socket(role)as c:return c.execute("SELECT revisi FROM lajur.kas_bank_revisi WHERE akun='1130'").fetchone()[0]
  def post(action,data,client=a,headers=origin):return client.post(path+'/'+action,data=data,headers=headers)
  def receipt(key):return admin.execute('SELECT hasil FROM lajur.kas_bank_permintaan WHERE perusahaan_id=%s AND kunci=%s',(company,key)).fetchone()
  initial=all_old(admin)
  ok(TestClient(app,base_url=base).get(path).status_code==401,'anonymous_denied')
  response=a.get(path);ok(response.status_code==200 and 'Tambah bukti rekening koran manual'in response.text and 'name="bank"'in response.text,'real_session_scaffold_and_loaded_forms')
  (OUT/'http-before.html').write_text(response.text)
  req=dict(auth,key=str(uuid4()),revision=revision(),tanggal='2026-12-07',arah='masuk',jumlah='123,45',referensi='HTTP-A-12345',deskripsi='Bukti HTTP sintetis',konfirmasi='rekening_koran_bank')
  for label,change,headers in [('missing_csrf',{'csrf':''},origin),('foreign_csrf',{'csrf':'x'*48},origin),('unicode_csrf',{'csrf':'é'*48},origin),('foreign_origin',{}, {'origin':'https://other.invalid'}),('stale_company',{'company':str(actors['lajur_pilot_b'][1])},origin)]:
   bad=dict(req,**change);r=post('manual',bad,headers=headers);ok(r.status_code in(403,409,422)and receipt(req['key'])is None,label+'_no_rpc')
  r=post('manual',req);ok(r.status_code==303,'manual_post_committed')
  statement=receipt(req['key'])[0];ok(post('manual',req).status_code==303 and receipt(req['key'])[0]==statement,'manual_retry_same_receipt')
  changed=dict(req,jumlah='123,46');r=post('manual',changed);ok(r.status_code==409 and req['key']in r.text and 'Ulangi permintaan yang sama'in r.text,'payload_conflict_preserves_key')
  with socket('lajur_pilot_a')as c:
   j,ordinal=c.execute("SELECT j.id,b.urutan FROM lajur.jurnal j JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)WHERE b.akun='1130'AND b.debit>0 AND NOT EXISTS(SELECT FROM lajur.kas_bank_alokasi x WHERE(x.perusahaan_id,x.jurnal_id,x.urutan)=(b.perusahaan_id,b.jurnal_id,b.urutan)) ORDER BY j.id LIMIT 1").fetchone()
  request_key=str(uuid4());review=dict(auth,key=request_key,revision=revision(),bank=statement['id'],journal=str(j)+':'+str(ordinal),amount='20,00',catatan='Diperiksa manusia sintetis')
  preview=post('periksa',review);ok(preview.status_code==200 and 'Konfirmasi pasangan'in preview.text and receipt(request_key)is None,'preview_has_no_write')
  f=Inputs(preview.text).fields;f['konfirmasi']='cocok'
  r=post('cocok',f);ok(r.status_code==303,'confirm_match_committed')
  group=receipt(request_key)[0]
  with socket('lajur_pilot_a')as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');state=reader.read(c,'1130')['rows'];ok(next(x for x in state if str(x['id'])==statement['id'])['status']=='sebagian','status_partial_from_actual_http_allocation')
  ok(post('cocok',f).status_code==303,'match_retry_same_key')
  foreign=dict(review,**credentials['lajur_pilot_b'],key=str(uuid4()),revision=revision('lajur_pilot_b'))
  ok(post('periksa',foreign,client=b).status_code==409,'tenant_b_cannot_preview_a_pair')
  forged=dict(f,**credentials['lajur_pilot_b'],key=str(uuid4()),revision=revision('lajur_pilot_b'))
  ok(post('cocok',forged,client=b).status_code==409,'tenant_b_cannot_write_a_pair')
  wrong=json.loads(f['payload']);wrong['akun']='1110';ok(post('cocok',dict(f,key=str(uuid4()),payload=json.dumps(wrong))).status_code==409,'path_payload_account_mismatch')
  stale=dict(f,key=str(uuid4()),revision=0);ok(post('cocok',stale).status_code==409 and receipt(stale['key'])is None,'stale_revision_atomic')
  cancel=dict(auth,key=str(uuid4()),revision=revision(),cocok_id=group['id'],alasan='Pasangan keliru, koreksi sintetis',konfirmasi='batal')
  ok(post('batal',cancel).status_code==303,'cancel_http_committed')
  ok(post('cocok',f).status_code==303,'replay_cancelled_match_redirects_current_state')
  with socket('lajur_pilot_a')as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');row=next(x for x in reader.read(c,'1130')['rows']if str(x['id'])==statement['id']);ok(row['status']=='belum_cocok'and row['teralokasi']==0,'cancelled_match_replay_does_not_reactivate')
  ok(post('batal',cancel).status_code==303,'cancel_retry_receipt')
  before=all_old(admin);ok(before==initial,'all_142_old_tables_4_sequences_unchanged_by_http')
  # A request whose commit succeeded but response acknowledgement was lost.
  uncertain=dict(req,key=str(uuid4()),revision=revision(),referensi='HTTP-uncertain')
  original=api.write
  def lost_ack(*args,**kwargs):
   result=original(*args,**kwargs);args[0].commit();raise __import__('psycopg').OperationalError('synthetic lost response')
  with patch.object(api,'write',lost_ack):r=post('manual',uncertain)
  ok(r.status_code==409 and uncertain['key']in r.text and 'belum tersimpan'not in r.text,'uncertain_commit_retains_key_no_false_unsaved')
  ok(post('manual',uncertain).status_code==303 and receipt(uncertain['key'])is not None,'uncertain_retry_recovers_one_receipt')
  ok(admin.execute('SELECT count(*)FROM lajur.kas_bank_baris_bank WHERE perusahaan_id=%s AND referensi=%s',(company,'HTTP-uncertain')).fetchone()==(1,),'uncertain_no_duplicate_statement')
  # Refuse streaming private content after membership changes while loading.
  original_read=reader.read;triggered=False
  def revoke(*args,**kwargs):
   nonlocal triggered
   value=original_read(*args,**kwargs)
   if not triggered:admin.execute('UPDATE lajur.keanggotaan SET aktif=false WHERE pengguna_id=%s AND perusahaan_id=%s',actors['lajur_pilot_a']);triggered=True
   return value
  try:
   with patch.object(reader,'read',revoke):r=a.get(path)
   ok('Data belum dapat ditampilkan'in r.text and 'HTTP-A-12345'not in r.text,'revoked_during_stream_suppresses_content')
  finally:admin.execute('UPDATE lajur.keanggotaan SET aktif=true WHERE pengguna_id=%s AND perusahaan_id=%s',actors['lajur_pilot_a'])
  for n in(10,20,50,100):ok(a.get(path+'?sisi=jurnal&status=belum_diverifikasi&per_page='+str(n)).status_code==200,'paging_'+str(n))
  with patch.dict(os.environ,{'RAILWAY_TEST_SCOPE':'refuse'}):ok(a.get(path).status_code==404,'draft_refuses_hosted_environment')
  final=a.get(path);(OUT/'http-after.html').write_text(final.text)
  summary=dict(status='PASS_TARGETED_HTTP_EXACT59_BASELINE',checks=len(checks),details=checks,baseline='47/47 before draft',postgres='18.7',old_tables=142,old_sequences=4,main_router_registered=False,hosted=False)
  (OUT/'http-result.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps({k:v for k,v in summary.items()if k!='details'}))
if __name__=='__main__':main()
