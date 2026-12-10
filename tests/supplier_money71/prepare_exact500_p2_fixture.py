"""One fresh, local synthetic capacity fixture. No hosted access or secret output.
Archives and exact-role bootstrap remain private inside local containers.
"""
from pathlib import Path
import io,json,subprocess,sys,tarfile,hashlib,uuid
W=Path(__file__).resolve().parents[2];R=W/'docs/qa/paket-pemasok-lot71';O=R/'PACKAGE72-P2-EXACT500-SOURCE70-FIXTURE.json';assert not O.exists(),'Read existing receipt; no create retry'
D=['/usr/local/bin/docker','--context','desktop-linux'];source='186805c9d82a5387ff612fc020c3db377ee17908b15aeab8a5dc709dca6a4317'
P=Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime/penerimaan-po')
image='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8';operation=uuid.uuid4().hex
r=dict(status='BEFORE_CREATE_OWNED_SYNTHETIC_CAPACITY_FIXTURE',operation=operation,owner='root',image=image,source_container=source,network='none',memory=500000000,cpus=.5,full_ci=False)
def save():O.write_text(json.dumps(r,indent=2)+'\n')
def run(args,body=None,timeout=40):
 x=subprocess.run(D+args,input=body,capture_output=True,timeout=timeout)
 if x.returncode:raise RuntimeError('Local fixture command failed; private result bytes='+str(len(x.stderr)))
 return x.stdout
save()
try:
 meta=json.loads(run(['inspect',source]))[0];assert meta['Id']==source and meta['Image']==image and meta['HostConfig']['NetworkMode']=='none'
 # Export only the exact owned synthetic70 database. No hosted source or data.
 check=run(['exec','-u','postgres',source,'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres','-c',"SELECT lajur.registri_uang_muka70(),(SELECT count(*)FROM pg_tables WHERE schemaname='lajur');"])
 assert check.strip()==b'611eb2aec3fb8507c195f94301559b3dcd052b437e4bac1b755385105045872f|200'
 raw=run(['exec','-u','postgres',source,'pg_dump','-Fc','-d','postgres'],timeout=45);pin=hashlib.sha256(raw).hexdigest()
 assert raw.startswith(b'PGDMP')
 roles=run(['exec',source,'gosu','postgres','/usr/lib/postgresql/18/bin/pg_dumpall','-h','/var/run/postgresql','-U','postgres','--roles-only','--no-role-passwords'])
 roles=roles.replace(b'CREATE ROLE postgres;\n',b'')
 assert b'PASSWORD 'not in roles
 auth=run(['exec','bcdc46355ddf','cat','/tmp/lajur-native68/runtime/auth.private.json'])
 name='lajur-package72-exact500-'+operation[:12]
 cid=run(['create','--name',name,'--network','none','--memory','500000000','--memory-swap','500000000','--cpus','.5','--shm-size','64m','--tmpfs','/var/lib/postgresql:rw,nosuid,nodev,size=1073741824,mode=0700,uid=999,gid=999','--label','lajur.fixture=synthetic','--label','lajur.owner=root','--label','lajur.operation='+operation,'--entrypoint','/bin/sleep',image,'infinity']).decode().strip()
 r.update(status='CONTAINER_CREATED',container=cid,name=name,source_archive_sha256=pin);save();run(['start',cid])
 child=(P/'prepare-native68-child.py').read_bytes();r['init_script_sha256']=hashlib.sha256(child).hexdigest();save()
 init=json.loads(run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',child.decode()],json.dumps(dict(locale='en_US.utf8',host='lajur-fixture68.railway.internal')).encode(),90));assert init['status']=='PASS_EMPTY_NATIVE68_TLS_FIXTURE'
 r.update(status='EMPTY_TLS_FIXTURE_READY',initialization=init);save()
 files={'source70.dump':raw,'roles.sql':roles,'auth.private.json':auth};stream=io.BytesIO()
 with tarfile.open(fileobj=stream,mode='w')as t:
  for n,b in files.items():
   m=tarfile.TarInfo(n);m.size=len(b);m.mode=0o600;m.uid=m.gid=999;t.addfile(m,io.BytesIO(b))
 run(['exec',cid,'gosu','postgres','mkdir','-m','700','/var/lib/postgresql/package72-bootstrap'])
 run(['exec','-i',cid,'tar','-C','/var/lib/postgresql/package72-bootstrap','-xf','-'],stream.getvalue())
 bootstrap='''from pathlib import Path
import subprocess,json,sys,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
root=Path('/var/lib/postgresql/package72-bootstrap')
for args in [ ['psql','-X','-v','ON_ERROR_STOP=1','-d','postgres','-f',str(root/'roles.sql')], ['pg_restore','--exit-on-error','--single-transaction','-d','postgres',str(root/'source70.dump')]]:
 with(root/(args[0]+'.private.log')).open('xb')as log:
  p=subprocess.run(['/usr/lib/postgresql/18/bin/'+args[0],*args[1:]],stdout=log,stderr=log,timeout=35);assert p.returncode==0
# A fresh synthetic cluster has fresh role OIDs. Use the existing provisioning
# contract; only current bindings may change, historical actors remain intact.
auth=json.loads((root/'auth.private.json').read_text())
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 c.execute("SET LOCAL statement_timeout='8s'")
 for name,password in auth['db_passwords'].items():
  assert name in ['lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity']or name.startswith('lajur_sistem_')
  c.execute(sql.SQL('ALTER ROLE {} PASSWORD {}').format(sql.Identifier(name),sql.Literal(password)))
 facts={}
 for(table,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur' ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(t)::text FROM lajur.{} t ORDER BY to_jsonb(t)::text').format(sql.Identifier(table))).fetchall();facts[table]=dict(rows=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
 assert len(facts)==200
print(json.dumps(dict(restored={'postgres':dict(facts=facts)})))
'''
 payload=run(['exec','-i',cid,'gosu','postgres','/usr/local/bin/python','-B','-c',bootstrap],timeout=90)
 r.update(status='SOURCE70_RESTORED_NEW_SYNTHETIC_ONLY');save()
 provision=(P/'provision-native68-child2.py').read_bytes();r['provision_script_sha256']=hashlib.sha256(provision).hexdigest();save()
 identity_probe="import sys,json;sys.path.insert(0,'/tmp/qa-deps');import psycopg;\nwith psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:\n c.execute('SET TRANSACTION READ ONLY');row=c.execute(\"SELECT count(*)>0 AND bool_and(r.oid=e.role_oid)FROM lajur.eksekutor_perusahaan41 e LEFT JOIN pg_roles r ON r.rolname=e.role_name\").fetchone();print(json.dumps(dict(bindings_match=row[0])))"
 matched=json.loads(run(['exec',cid,'gosu','postgres','/usr/local/bin/python','-B','-c',identity_probe]))
 if matched['bindings_match']is True:
  provisioned=dict(status='PASS_FRESH_SYNTHETIC_IDENTITIES_ALREADY_EXACT',bindings_remapped=False)
 else:
  provisioned=json.loads(run(['exec','-i',cid,'gosu','postgres','/usr/local/bin/python','-B','-c',provision.decode()],payload,40));assert provisioned['status']=='PASS_NEW_SYNTHETIC_IDENTITIES_PROVISIONED_HISTORY_INTACT'

 r.update(status='PASS_FRESH_SYNTHETIC70_READY_FOR72_REHEARSAL',provisioning=provisioned);save();print(json.dumps({k:v for k,v in r.items()if k not in ['initialization','provisioning']}))
except BaseException as e:
 r.update(status='FAIL_STOP_RECONCILE_FRESH_FIXTURE',error_type=type(e).__name__,error=str(e));save();raise
