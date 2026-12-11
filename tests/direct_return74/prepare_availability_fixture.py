"""Availability QA: fresh synthetic credentials only.
Never reads auth/private credentials from any existing container.
Restores the approved synthetic DB archive; role export excludes passwords.
"""
from pathlib import Path
import io,json,subprocess,sys,tarfile,hashlib,uuid,argparse,re,secrets
parser=argparse.ArgumentParser();parser.add_argument('--manifest-name',default='FIXTURE74-SOURCE73.json');parser.add_argument('--system-test-auth',action='store_true');args=parser.parse_args()
assert re.fullmatch(r'FIXTURE74-SOURCE73(?:-[a-z0-9-]+)?\.json',args.manifest_name),'Only a local manifest basename is accepted'
W=Path(__file__).resolve().parents[2];R=W/'docs/qa/direct_return74';O=R/args.manifest_name;assert not O.exists(),'Read existing receipt; no create retry'
D=['/usr/local/bin/docker','--context','desktop-linux'];source='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
source_db='lajur_lot72_3a1cf21d19ea145f'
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
 check=run(['exec','-u','postgres',source,'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d',source_db,'-c',"SELECT lajur.registri_lot_fisik72(),(SELECT count(*)FROM pg_tables WHERE schemaname='lajur');"])
 assert check.strip()==b'12cb15cffbc9618109742d7a35491b84011f7e48bbb08a735bb84839a73aa0fc|212'
 prior=W.parent/'lajur-koreksi-pembayaran73-des10/docs/qa/payment_correction73'
 proof=json.loads((prior/'OPERATOR73-FINAL-PROOF.json').read_text());clean=json.loads((prior/'OPERATOR73-CLEANUP.json').read_text())
 archive=Path(clean['archive_path']);assert hashlib.sha256(archive.read_bytes()).hexdigest()==clean['archive_sha256'];expected=proof['target_restore']['sha256'];raw=None
 with tarfile.open(archive)as tf:
  for member in tf:
   if not member.isfile()or member.size<1000000:continue
   stream=tf.extractfile(member);head=stream.read(5)
   if head!=b'PGDMP':continue
   value=head+stream.read()
   if hashlib.sha256(value).hexdigest()==expected:assert raw is None;raw=value
 assert raw is not None;pin=hashlib.sha256(raw).hexdigest()

 assert raw.startswith(b'PGDMP')
 roles=run(['exec',source,'gosu','postgres','/usr/lib/postgresql/18/bin/pg_dumpall','-h','/var/run/postgresql','-U','postgres','--roles-only','--no-role-passwords'])
 roles=roles.replace(b'CREATE ROLE postgres;\n',b'')
 assert b'PASSWORD 'not in roles
 auth=json.dumps(dict(db_passwords={name:secrets.token_urlsafe(36)for name in ['lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity']})).encode()
 r['credential_provenance']='new random credentials for NEW cluster only; no existing auth file read';save()
 if args.system_test_auth:
  # Test secrets belong only to the NEW cluster bootstrapped below. Never
  # reset a source/existing role password or copy production System secrets.
  systems=run(['exec','-u','postgres',source,'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d',source_db,'-c',"SELECT role_name::text FROM lajur.eksekutor_perusahaan41 ORDER BY role_name;"]).decode().splitlines()
  assert len(systems)==2 and len(set(systems))==2 and all(re.fullmatch('lajur_sistem_[a-z0-9_]+',name)for name in systems)
  decoded=json.loads(auth);assert not any(k.startswith('lajur_sistem_')for k in decoded['db_passwords'])
  for name in systems:decoded['db_passwords'][name]=secrets.token_urlsafe(36)
  auth=json.dumps(decoded).encode();r['system_test_auth']=dict(generated_for_fresh_cluster_only=True,roles=systems,credentials_printed=False);save()
 name='lajur-direct-return74-'+operation[:12]
 cid=run(['create','--name',name,'--network','none','--memory','500000000','--memory-swap','500000000','--cpus','.5','--shm-size','64m','--tmpfs','/var/lib/postgresql:rw,nosuid,nodev,size=1073741824,mode=0700,uid=999,gid=999','--label','lajur.fixture=synthetic','--label','lajur.owner=root','--label','lajur.operation='+operation,'--entrypoint','/bin/sleep',image,'infinity']).decode().strip()
 r.update(status='CONTAINER_CREATED',container=cid,name=name,source_archive_sha256=pin);save();run(['start',cid])
 child=(P/'prepare-native68-child.py').read_bytes();r['init_script_sha256']=hashlib.sha256(child).hexdigest();save()
 init=json.loads(run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',child.decode()],json.dumps(dict(locale='en_US.utf8',host='lajur-fixture68.railway.internal')).encode(),90));assert init['status']=='PASS_EMPTY_NATIVE68_TLS_FIXTURE'
 r.update(status='EMPTY_TLS_FIXTURE_READY',initialization=init);save()
 files={'source73.dump':raw,'roles.sql':roles,'auth.private.json':auth};stream=io.BytesIO()
 with tarfile.open(fileobj=stream,mode='w')as t:
  for n,b in files.items():
   m=tarfile.TarInfo(n);m.size=len(b);m.mode=0o600;m.uid=m.gid=999;t.addfile(m,io.BytesIO(b))
 run(['exec',cid,'gosu','postgres','mkdir','-m','700','/var/lib/postgresql/return74-bootstrap'])
 run(['exec','-i',cid,'tar','-C','/var/lib/postgresql/return74-bootstrap','-xf','-'],stream.getvalue())
 bootstrap='''from pathlib import Path
import subprocess,json,sys,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
root=Path('/var/lib/postgresql/return74-bootstrap')
for args in [ ['psql','-X','-v','ON_ERROR_STOP=1','-d','postgres','-f',str(root/'roles.sql')], ['pg_restore','--exit-on-error','--single-transaction','-d','postgres',str(root/'source73.dump')]]:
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
 assert len(facts)==213
print(json.dumps(dict(restored={'postgres':dict(facts=facts)})))
'''
 payload=run(['exec','-i',cid,'gosu','postgres','/usr/local/bin/python','-B','-c',bootstrap],timeout=90)
 r.update(status='SOURCE73_RESTORED_NEW_SYNTHETIC_ONLY');save()
 provision=(P/'provision-native68-child2.py').read_bytes();r['provision_script_sha256']=hashlib.sha256(provision).hexdigest();save()
 identity_probe="import sys,json;sys.path.insert(0,'/tmp/qa-deps');import psycopg;\nwith psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:\n c.execute('SET TRANSACTION READ ONLY');row=c.execute(\"SELECT count(*)=4 AND bool_and(r.oid=e.role_oid)FROM(SELECT role_name,role_oid FROM lajur.eksekutor_perusahaan41 UNION ALL SELECT role_name,role_oid FROM lajur.prinsipal)e LEFT JOIN pg_roles r ON r.rolname=e.role_name\").fetchone();print(json.dumps(dict(bindings_match=row[0])))"
 matched=json.loads(run(['exec',cid,'gosu','postgres','/usr/local/bin/python','-B','-c',identity_probe]))
 if matched['bindings_match']is True:
  provisioned=dict(status='PASS_FRESH_SYNTHETIC_IDENTITIES_ALREADY_EXACT',bindings_remapped=False)
 else:
  provisioned=json.loads(run(['exec','-i',cid,'gosu','postgres','/usr/local/bin/python','-B','-c',provision.decode()],payload,40));assert provisioned['status']=='PASS_NEW_SYNTHETIC_IDENTITIES_PROVISIONED_HISTORY_INTACT'

 r.update(status='PASS_FRESH_SYNTHETIC73_READY_FOR74',provisioning=provisioned);save();print(json.dumps({k:v for k,v in r.items()if k not in ['initialization','provisioning']}))
except BaseException as e:
 r.update(status='FAIL_STOP_RECONCILE_FRESH_FIXTURE',error_type=type(e).__name__,error=str(e));save();raise
