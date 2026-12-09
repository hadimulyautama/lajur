"""Closed-period recovery delta on an owned native fixture, not the UI clone."""
import sys,json,uuid,traceback
from pathlib import Path
sys.path.insert(0,'/tmp/qa-deps')
import psycopg
from psycopg.types.json import Jsonb
root=Path('/tmp/lajur-native68/dp86-final');out=Path('/var/lib/postgresql/dp86-period70/period70.json');assert not out.exists();out.parent.mkdir(mode=0o700,exist_ok=False)
prior=json.loads((root/'recovery-race.json').read_text());assert prior['status']=='PASS_FINAL_SOURCE_RECOVERY_AND_CANONICAL_RACE'
auth=json.loads(Path('/var/lib/postgresql/dp86-bootstrap/auth.private.json').read_text());t='831c5c06-9595-4019-b496-bf1d363050a6';state=dict(status='STARTED',completed=[],fixture_only=True)
def record():out.write_text(json.dumps(state,indent=2,default=str)+'\n')
def app():return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_a',password=auth['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3)
def admin():return psycopg.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=True)
p=prior['results']['race_cancel_before_save']['command'].copy();p.update(request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),fingerprint=None)
try:
 record()
 with app()as c:p['fingerprint']=c.execute('SELECT lajur.pratinjau_uang_muka_pembelian70(%s)',(Jsonb(p),)).fetchone()[0]['fingerprint']
 with admin()as c:
  period=c.execute("SELECT id,awal,akhir,terbuka FROM lajur.periode WHERE perusahaan_id=%s AND '2026-12-01'BETWEEN awal AND akhir",(t,)).fetchall();assert len(period)==1 and period[0][3]is True
  journals=c.execute('SELECT id,md5(to_jsonb(j)::text)FROM lajur.jurnal j ORDER BY id').fetchall();lines=c.execute('SELECT md5(to_jsonb(b)::text)FROM lajur.baris_jurnal b ORDER BY to_jsonb(b)::text').fetchall()
  state.update(period_id=period[0][0],prior_open=True,command=p,status='BEFORE_SYNTHETIC_PERIOD_CLOSE');record()
  assert c.execute('UPDATE lajur.periode SET terbuka=false WHERE id=%s AND terbuka',(period[0][0],)).rowcount==1
 state['completed'].append('synthetic_period_closed');record()
 for rpc in ['pratinjau_uang_muka_pembelian70','simpan_uang_muka_pembelian70']:
  with app()as c:
   try:c.execute('SELECT lajur.'+rpc+'(%s)',(Jsonb(p),));raise AssertionError('Closed date allowed')
   except psycopg.Error as e:assert e.sqlstate=='22023';c.rollback()
  state['completed'].append(rpc+'_closed_rejected');record()
 with app()as c:
  ack=c.execute('SELECT lajur.batalkan_permintaan_uang_muka70(%s)',(Jsonb(p),)).fetchone()[0];assert ack==dict(state='cancelled',request_id=p['request_id']);c.commit()
 state['completed'].append('stale_intent_can_be_closed_without_financial_posting');record()
finally:
 if 'period'in locals():
  with admin()as c:
   actual=c.execute('SELECT id,awal,akhir,terbuka FROM lajur.periode WHERE id=%s',(period[0][0],)).fetchone();assert actual[:3]==period[0][:3]
   if actual[3]is False:assert c.execute('UPDATE lajur.periode SET terbuka=true WHERE id=%s AND NOT terbuka',(period[0][0],)).rowcount==1
   assert c.execute('SELECT id,awal,akhir,terbuka FROM lajur.periode WHERE id=%s',(period[0][0],)).fetchone()==period[0]
   assert c.execute('SELECT id,md5(to_jsonb(j)::text)FROM lajur.jurnal j ORDER BY id').fetchall()==journals
   assert c.execute('SELECT md5(to_jsonb(b)::text)FROM lajur.baris_jurnal b ORDER BY to_jsonb(b)::text').fetchall()==lines
  state['completed'].append('period_restored_journals_lines_unchanged');record()
assert len(state['completed'])==5
state['status']='PASS_CLOSED_PERIOD_SAVE_PREVIEW_AND_RECOVERY';record();print(json.dumps(dict(status=state['status'],completed=state['completed'])))
