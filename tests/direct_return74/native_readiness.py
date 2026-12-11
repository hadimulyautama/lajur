"""Exact candidate reader sync/async/System selection on genuine fixture roles."""
from pathlib import Path
import argparse,io,json,subprocess,tarfile,hashlib,re
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';parser=argparse.ArgumentParser();parser.add_argument('--manifest-name',default='FIXTURE74-SOURCE73-catalogue1.json');parser.add_argument('--receipt-prefix',default='CANDIDATE74-NATIVE-READINESS');parser.add_argument('--runtime-folder',default='metadata74');args=parser.parse_args();assert re.fullmatch(r'metadata74(?:-[a-z0-9-]+)?',args.runtime_folder);folder='/var/lib/postgresql/'+args.runtime_folder;assert re.fullmatch(r'FIXTURE74-SOURCE73(?:-[a-z0-9-]+)?\.json',args.manifest_name)and re.fullmatch(r'CANDIDATE74-[A-Z0-9-]+',args.receipt_prefix);m=json.loads((Q/args.manifest_name).read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION';o=Q/(args.receipt_prefix+'.json');assert not o.exists()
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
files=sorted((W/'rebuild/app').glob('*.py'));stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as tf:
 for p in files:
  b=p.read_bytes();entry=tarfile.TarInfo('app/'+p.name);entry.size=len(b);entry.mode=0o600;entry.uid=entry.gid=999;tf.addfile(entry,io.BytesIO(b))
subprocess.run(d+['exec','-u','postgres',m['container'],'mkdir','-m','700',folder],check=True,capture_output=True)
subprocess.run(d+['exec','-i','-u','postgres',m['container'],'tar','-C',folder,'-xf','-'],input=stream.getvalue(),check=True,capture_output=True)
child=r'''import sys,json,asyncio,time
from pathlib import Path
sys.path[:0]=['/tmp/qa-deps','/var/lib/postgresql/metadata74'];import psycopg
from app import financial_startup74 as gate,aset_gate62 as asset
a=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text())
def params(role):return dict(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=a['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3)
r=dict(status='RUNNING_NATIVE74_READONLY',full_ci=False,beta_touched=False,worker_posting_tested=False)
started=time.monotonic()
with psycopg.connect(**params('lajur_pilot_a'))as c:
 c.execute('SET TRANSACTION READ ONLY');who=c.execute('SELECT session_user,current_user,k.perusahaan_id::text,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())FROM lajur.konteks()k').fetchone();assert who[0]==who[1]=='lajur_pilot_a'and who[3]is True
 r['health']=asset.health_readiness(c);assert r['health']==(True,True,True)
 r['system']=asset.system_catalogue(c);assert r['system']==gate.SYSTEM_AFTER
 r['registry']=c.execute(gate.REGISTRY).fetchone()[0];assert r['registry']==gate.MIGRATION_SHA
async def check():
 async with await psycopg.AsyncConnection.connect(**params('lajur_pilot_b'))as c:
  await c.execute('SET TRANSACTION READ ONLY');assert await asset.async_ready(c)
  row=await(await c.execute('SELECT session_user,current_user,k.perusahaan_id::text,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())FROM lajur.konteks()k')).fetchone();assert row[0]==row[1]=='lajur_pilot_b'and row[3]is True
  return dict(role=row[0],company=row[2],ready=True,tls=True)
r['async_company_b']=asyncio.run(check());r['elapsed_single_sequence_seconds']=round(time.monotonic()-started,3);r['status']='PASS_NATIVE_SYNC_ASYNC_HEALTH_SYSTEM_SELECTOR_FIXTURE_ONLY';print(json.dumps(r))
'''
child=child.replace('/var/lib/postgresql/metadata74',folder)
p=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],text=True,capture_output=True,timeout=110)
o.with_suffix('.stdout.log').write_text(p.stdout);o.with_suffix('.stderr.log').write_text(p.stderr)
if p.returncode:o.write_text(json.dumps(dict(status='FAIL_NATIVE_READINESS',exit=p.returncode),indent=2)+'\n');print(p.stderr[-2400:]);raise SystemExit(p.returncode)
v=json.loads(p.stdout);v['source_files']={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in files};o.write_text(json.dumps(v,indent=2)+'\n');print(json.dumps({k:v[k]for k in ['status','health','system','registry','async_company_b','elapsed_single_sequence_seconds']}))
