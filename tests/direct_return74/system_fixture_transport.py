"""Real System connection transport against a freshly bootstrapped fixture73.
Read-only identity/queue baseline, not worker dispatch or candidate74 readiness.
"""
from pathlib import Path
import argparse,io,json,subprocess,tarfile,hashlib
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-system1.json').read_text());assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74'and m['system_test_auth']['generated_for_fresh_cluster_only']is True;parser=argparse.ArgumentParser();parser.add_argument('--attempt',type=int,default=1);args=parser.parse_args();assert 1<=args.attempt<=9;out=Q/('SYSTEM74-TRANSPORT-BASELINE73.json'if args.attempt==1 else f'SYSTEM74-TRANSPORT-BASELINE73-v{args.attempt}.json');assert not out.exists();d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
files=[W/'rebuild/app'/name for name in ['__init__.py','db.py','konfigurasi.py','jadwal_runner.py']];stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as t:
 for p in files:
  b=p.read_bytes();e=tarfile.TarInfo('app/'+p.name);e.size=len(b);e.mode=0o600;e.uid=e.gid=999;t.addfile(e,io.BytesIO(b))
folder='/var/lib/postgresql/system-transport74';
if args.attempt==1:
 subprocess.run(d+['exec','-u','postgres',m['container'],'mkdir','-m','700',folder],check=True,capture_output=True);subprocess.run(d+['exec','-i','-u','postgres',m['container'],'tar','-C',folder,'-xf','-'],input=stream.getvalue(),check=True,capture_output=True)
else:
 check="from pathlib import Path;import hashlib,json,sys;p=Path(sys.argv[1]);expected=json.loads(sys.argv[2]);assert all(hashlib.sha256((p/'app'/k).read_bytes()).hexdigest()==v for k,v in expected.items())"
 subprocess.run(d+['exec','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',check,folder,json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in files})],check=True,capture_output=True)

child=r'''from pathlib import Path
import json,sys,os,asyncio
sys.path.insert(0,'/tmp/qa-deps');import psycopg
sys.path[:0]=['/tmp/qa-deps','/var/lib/postgresql/system-transport74'];from app import jadwal_runner as engine
a=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text());passwords={k:v for k,v in a['db_passwords'].items()if k.startswith('lajur_sistem_')};assert len(passwords)==2
os.environ.update(LAJUR_DB_HOST='lajur-fixture68.railway.internal',LAJUR_DB_NAME='postgres',LAJUR_DB_USER='lajur_pilot_identity',LAJUR_DB_PASSWORD=a['db_passwords']['lajur_pilot_identity'],LAJUR_DB_CA='/tmp/lajur-native68/public-ca.pem',LAJUR_SYSTEM_PASSWORDS_JSON=json.dumps(passwords),RAILWAY_PROJECT_ID='5518c07b-e1c9-4876-ae5c-89ac304ca476',RAILWAY_ENVIRONMENT_ID='d88245f4-e0cc-4040-83ea-4ea6406ff50b',LAJUR_DB_SERVICE_ID='83038144-9a2f-47f7-9644-7346cea62ea6')
async def main():
 r=dict(status='RUNNING_REAL_SYSTEM_TRANSPORT_BASELINE73',roles=[],full_ci=False,beta_touched=False,dispatch_tested=False,candidate74_readiness_tested=False)
 identity=await engine.system_connection()
 try:
  await identity.execute('SET TRANSACTION READ ONLY');principals=await(await identity.execute(engine.SYSTEM_PRINCIPALS,('',))).fetchall();assert len(principals)==2
 finally:await identity.close()
 for role,company in principals:
  c=await engine.system_connection(role)
  try:
   await c.execute('SET TRANSACTION READ ONLY');who=await(await c.execute('SELECT session_user,current_user,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())')).fetchone();assert who[0]==who[1]==role and who[2]is True
   try:
    async with c.transaction():await c.execute('SELECT * FROM lajur.konteks()')
    raise AssertionError('Private identity helper exposed')
   except psycopg.errors.InsufficientPrivilege:pass
   # The official queue validates _konteks_susut63('sistem') internally. Do
   # not grant the service direct access to its private context helper.
   queue=await(await c.execute('SELECT * FROM lajur.aset_susut_jatuh_tempo62(%s,%s)',(10,[]))).fetchall();assert len(queue)<=10
   r['roles'].append(dict(role=role,company=str(company),system_context_checked_by_queue=True,private_context_denied=True,tls=True,queue_count=len(queue),connection_closed=True))
  finally:await c.close()
 r['status']='PASS_REAL_SYSTEM_CONNECTION_TLS_CONTEXT_AND_QUEUE_BASELINE73';return r
print(json.dumps(asyncio.run(main())))
'''
r=dict(status='INTENT_REAL_SYSTEM_TRANSPORT_BASELINE73',operation=m['operation'],source_pins={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in files});out.write_text(json.dumps(r,indent=2)+'\n');x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],capture_output=True,text=True,timeout=45);out.with_suffix('.stdout.log').write_text(x.stdout);out.with_suffix('.stderr.log').write_text(x.stderr)
if x.returncode:r.update(status='FAIL_STOP_SYSTEM_TRANSPORT',exit=x.returncode,error=x.stderr[-2000:])
else:r.update(json.loads(x.stdout))
out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));raise SystemExit(x.returncode)
