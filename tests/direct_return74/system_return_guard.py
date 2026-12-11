"""Exact candidate74 real System transport/no-due loop and stale dispatch guard.
Not evidence of historical depreciation or a concurrent stop/worker race.
"""
from pathlib import Path
import json,subprocess,hashlib
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-system1.json').read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION';proof=json.loads((Q/'CANDIDATE74-ASSET-SYSTEM1-READINESS.json').read_text());assert proof['status']=='PASS_NATIVE_SYNC_ASYNC_HEALTH_SYSTEM_SELECTOR_FIXTURE_ONLY';assert all(hashlib.sha256((W/'rebuild/app'/k).read_bytes()).hexdigest()==v for k,v in proof['source_files'].items());seed=json.loads((Q/'ASSET74-STOP-SYSTEM1.json').read_text());assert seed['status']=='PASS_PUBLIC_ASSET_RETURN_ATOMIC_STOP_REPLAY_AND_ACTIVATION_GUARD';out=Q/'ASSET74-REAL-SYSTEM-RETURN-GUARD.json';assert not out.exists();d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''from pathlib import Path
import json,sys,os,asyncio,uuid
sys.path[:0]=['/tmp/qa-deps','/var/lib/postgresql/metadata74'];import psycopg
from app import jadwal_runner as engine,aset_susut62_runner as runner,aset_register as register,aset_gate62 as gate
a=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text());seed=json.loads(sys.argv[1]);passwords={k:v for k,v in a['db_passwords'].items()if k.startswith('lajur_sistem_')}
os.environ.update(LAJUR_DB_HOST='lajur-fixture68.railway.internal',LAJUR_DB_NAME='postgres',LAJUR_DB_USER='lajur_pilot_identity',LAJUR_DB_PASSWORD=a['db_passwords']['lajur_pilot_identity'],LAJUR_DB_CA='/tmp/lajur-native68/public-ca.pem',LAJUR_ROLE_PASSWORDS_JSON=json.dumps({k:v for k,v in a['db_passwords'].items()if k in ['lajur_pilot_a','lajur_pilot_b']}),LAJUR_SYSTEM_PASSWORDS_JSON=json.dumps(passwords),RAILWAY_PROJECT_ID='5518c07b-e1c9-4876-ae5c-89ac304ca476',RAILWAY_ENVIRONMENT_ID='d88245f4-e0cc-4040-83ea-4ea6406ff50b',LAJUR_DB_SERVICE_ID='83038144-9a2f-47f7-9644-7346cea62ea6',LAJUR_POSTING_ENABLED='1',LAJUR_ASET_TETAP_ENABLED='1',LAJUR_ASET_TETAP_WRITE_ENABLED='1',LAJUR_ASET_SUSUT_RUNNER_ENABLED='1')
def observe():
 with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_a',password=a['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem')as c:
  c.execute('SET TRANSACTION READ ONLY');row=c.execute("SELECT count(*),md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x").fetchone();return row
before=observe()
async def main():
 r=dict(status='RUNNING_REAL_SYSTEM_RETURN_GUARD',ticks=[],full_ci=False,beta_touched=False,historical_depreciation_tested=False,concurrent_race_tested=False);state=engine.State();stop=asyncio.Event()
 for i in range(2):
  tick=await runner.tick(state,stop);r['ticks'].append(tick)
  assert not any(tick.get(k,0)for k in ['selected','committed','failed','conflicts','errors','timed_out'])and not tick.get('disabled')and not tick.get('not_ready')
 role='lajur_sistem_'+seed['company'].replace('-','');c=await engine.system_connection(role)
 try:
  key=str(uuid.uuid4());args=(seed['asset'],1,1,key)
  first=(await(await c.execute('SELECT lajur.jalankan_susut_aset62(%s,%s,%s,%s)',args)).fetchone())[0];await c.commit();assert first['jenis']=='dihentikan'and first['jurnal']is None
  repeated=(await(await c.execute('SELECT lajur.jalankan_susut_aset62(%s,%s,%s,%s)',args)).fetchone())[0];await c.commit();assert repeated==first
  r['stale_dispatch']=dict(result=first,retry_same_request=True,role=role,tls=c.pgconn.ssl_in_use)
 finally:await c.close()
 return r
r=asyncio.run(main());after=observe();assert before==after
with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_a',password=a['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem')as c:
 c.execute('SET TRANSACTION READ ONLY');assert gate.ready(c);item={'id':uuid.UUID(seed['asset'])};register._book_summaries(c,[item]);assert item['book_verified']and item['book_value']==0 and item['disposed_return'];r['formal_register_book_value']=0;r['formal_register_reconciled']=True
r.update(status='PASS_EXACT_SYSTEM_NO_DUE_LOOP_STALE_RETURN_DISPATCH_AND_REGISTER',journal_unchanged=True,journal_rows=after[0],connections_closed=True);print(json.dumps(r))
'''
out.write_text(json.dumps(dict(status='INTENT_REAL_SYSTEM_RETURN_GUARD',operation=m['operation']),indent=2)+'\n');x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child,json.dumps(seed)],capture_output=True,text=True,timeout=95);out.with_suffix('.stdout.log').write_text(x.stdout);out.with_suffix('.stderr.log').write_text(x.stderr)
if x.returncode:r=dict(status='FAIL_STOP_RECONCILE_REAL_SYSTEM_RETURN_GUARD',exit=x.returncode,error=x.stderr[-2500:])
else:r=json.loads(x.stdout)
out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));raise SystemExit(x.returncode)
