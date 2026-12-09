from pathlib import Path
import json,subprocess,hashlib,sys,tarfile,io,os
W=Path(__file__).resolve().parents[3];R=W/'docs/qa/dp-pembelian86';D=['/usr/local/bin/docker','--context','desktop-linux'];lab=json.loads((R/'FRESH70-READERFINAL-LAB.json').read_text());cid=lab['container'];out=R/'OPERATOR70-READERFINAL-PREPARE.json';assert not out.exists()
sys.path.insert(0,str(W/'rebuild/tools'))
import advances70_bundle as bundle,advances70_maintenance as op
assert op.pinned()
meta=json.loads(subprocess.check_output(D+['inspect',cid]))[0];assert meta['State']['Running']and meta['Id']==cid and meta['Image']==lab['image']and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
probe="""import sys,json,shutil
sys.path.insert(0,'/tmp/qa-deps')
import psycopg
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 c.execute('SET TRANSACTION READ ONLY')
 assert c.execute("SELECT current_database(),current_user,current_setting('server_version_num'),current_setting('data_directory')").fetchone()==('postgres','postgres','180007','/var/lib/postgresql/18/docker')
 assert c.execute("SELECT count(*) FROM pg_tables WHERE schemaname='lajur'").fetchone()==(197,)
 assert c.execute('SELECT count(*) FROM lajur.migrasi_modul').fetchone()==(66,)
 assert c.execute("SELECT count(*) FROM pg_stat_activity WHERE datname='postgres'AND pid<>pg_backend_pid()AND backend_type='client backend'").fetchone()==(0,)
 bindings=c.execute("SELECT p.role_name::text,p.role_oid::bigint,p.pengguna_id::text,p.perusahaan_id::text FROM lajur.eksekutor_perusahaan41 p JOIN pg_roles r ON(r.rolname,r.oid)=(p.role_name,p.role_oid)ORDER BY p.role_name").fetchall();assert len(bindings)==2
 usage=c.execute("SELECT pg_database_size('postgres')").fetchone()[0];free=shutil.disk_usage('/var/lib/postgresql').free;assert free>=max(512*1024**2,5*usage+256*1024**2)
 print(json.dumps(dict(bindings=bindings,database_bytes=usage,free_bytes=free)))
"""
x=subprocess.run(D+['exec',cid,'gosu','postgres','python','-B','-c',probe],capture_output=True,timeout=15);assert x.returncode==0,'Fixture source preflight failed'
actual=json.loads(x.stdout)
att=dict(status='ATTESTED_OWNED_SYNTHETIC_CONTAINER',owner='root',network_mode='none',container_id=cid,image_id=lab['image'])
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=W,text=True).strip()
cfg,sql=bundle.prepare('fixture',actual['bindings'],source_app_sha=head,source_db_sha='0d735836d3b66a8a9f5f72b0bfbf779a714463b3',fixture_attestation=att)
prior=os.environ.get('LAJUR_ADVANCES70_OPERATOR_FIXTURE');os.environ['LAJUR_ADVANCES70_OPERATOR_FIXTURE']='SYNTHETIC_CORE_ONLY'
try:op.validate(cfg,sql)
finally:
 if prior is None:os.environ.pop('LAJUR_ADVANCES70_OPERATOR_FIXTURE',None)
 else:os.environ['LAJUR_ADVANCES70_OPERATOR_FIXTURE']=prior
rep=dict(status='BEFORE_PRIVATE_STAGE',container=cid,operation=cfg['operation'],source_commit=head,source_preflight=actual,config_sha=hashlib.sha256(json.dumps(cfg,sort_keys=True).encode()).hexdigest(),sql_sha=hashlib.sha256(sql).hexdigest(),dependencies=op.dependencies())
out.write_text(json.dumps(rep,indent=2))
files={'advances70_maintenance.py':(W/'rebuild/tools/advances70_maintenance.py').read_bytes(),'migration0070.sql':sql,'config.json':json.dumps(cfg,sort_keys=True).encode()}
for name,pin in op.dependencies().items():
 raw=(W/'rebuild/tools'/name).read_bytes();assert hashlib.sha256(raw).hexdigest()==pin;files[name]=raw
scope=json.dumps(dict(purpose='LAJUR_INTERNAL_MAINTENANCE',version=1,target=dict(kind='fixture',owner='root',container_id=cid))).encode()
stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as t:
 for name,raw in files.items():
  info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o600;info.uid=info.gid=999;t.addfile(info,io.BytesIO(raw))
prepare="""from pathlib import Path
import sys,os,json,base64
p=json.load(sys.stdin);root=Path('/var/lib/postgresql/lajur-release-advances70');assert not root.exists();root.mkdir(mode=0o700);os.chown(root,999,999);code=root/'code';code.mkdir(mode=0o700);os.chown(code,999,999)
ns=Path('/var/lib/postgresql/lajur-maintenance');assert not ns.exists();ns.mkdir(mode=0o700);os.chown(ns,999,999);f=ns/'scope.json';f.write_bytes(base64.b64decode(p['scope']));f.chmod(0o600);os.chown(f,999,999);assert ns.is_dir()and not ns.is_symlink()and ns.stat().st_uid==999 and ns.stat().st_mode&0o777==0o700
f=ns/'scope.json';raw=base64.b64decode(p['scope']);assert f.is_file()and not f.is_symlink()and f.stat().st_nlink==1 and f.stat().st_uid==999 and f.stat().st_mode&0o777==0o600 and json.loads(f.read_text())==json.loads(raw)
print('EXISTING_OWNED_SCOPE_VERIFIED_NEW_OPERATOR_NAMESPACE_READY')
"""
import base64
x=subprocess.run(D+['exec','-i',cid,'python','-B','-c',prepare],input=json.dumps(dict(scope=base64.b64encode(scope).decode())).encode(),capture_output=True,timeout=10);assert x.returncode==0,'Read staging phase before repeat'
rep['status']='PRIVATE_NAMESPACE_CREATED';out.write_text(json.dumps(rep,indent=2))
x=subprocess.run(D+['exec','-i',cid,'tar','-C','/var/lib/postgresql/lajur-release-advances70/code','-xf','-'],input=stream.getvalue(),capture_output=True,timeout=15);assert x.returncode==0
verify="""from pathlib import Path
import json,hashlib,os,sys
root=Path('/var/lib/postgresql/lajur-release-advances70/code');p=json.load(sys.stdin)
for n,pin in p.items():
 f=root/n;assert f.is_file()and f.stat().st_uid==999 and f.stat().st_mode&0o777==0o600 and hashlib.sha256(f.read_bytes()).hexdigest()==pin
 with f.open('rb')as s:os.fsync(s.fileno())
print('SEALED_ALL_FILES_VERIFIED')
"""
pins={n:hashlib.sha256(v).hexdigest()for n,v in files.items()}
x=subprocess.run(D+['exec','-i',cid,'python','-B','-c',verify],input=json.dumps(pins).encode(),capture_output=True,timeout=10);assert x.returncode==0
rep.update(status='PASS_SEALED_FIXTURE_OPERATOR_READY_NOT_RUN',files=pins);out.write_text(json.dumps(rep,indent=2));print(json.dumps({k:v for k,v in rep.items()if k not in ['dependencies','files','source_preflight']}))
