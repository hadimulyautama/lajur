"""Stage sealed73 only in the already-created isolated capacity fixture.
No operation, freeze or migration is launched by this script.
"""
import hashlib,io,json,os,subprocess,sys,tarfile,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];F=ROOT/'docs/qa/payment_correction73';sys.path[:0]=[str(ROOT/'rebuild/tools'),str(ROOT/'rebuild')]
import payment_correction73_bundle as bundle
import payment_correction73_maintenance as op
D=['/usr/local/bin/docker','--context','desktop-linux'];m=json.loads((F/'OPERATOR73-SOURCE72-FIXTURE.json').read_text());assert m['status']=='PASS_FRESH_SYNTHETIC72_READY_FOR73_REHEARSAL'
cid=m['container'];out=F/'OPERATOR73-STAGED.json';assert not out.exists();assert op.pinned()
def run(args,body=None,timeout=30):
 q=subprocess.run(D+args,input=body,capture_output=True,timeout=timeout)
 if q.returncode:raise RuntimeError(q.stderr.decode()[-2000:])
 return q.stdout
meta=json.loads(run(['inspect',cid]))[0];assert meta['Image']==m['image']and meta['HostConfig']['NetworkMode']=='none'and meta['Config']['Labels']=={'lajur.fixture':'synthetic','lajur.owner':'root','lajur.operation':m['operation']}and meta['HostConfig']['Memory']==500000000
probe="SELECT jsonb_build_object('schema',lajur.registri_lot_fisik72(),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'clients',(SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()),'bindings',(SELECT jsonb_agg(jsonb_build_array(p.role_name,p.role_oid::bigint,p.pengguna_id::text,p.perusahaan_id::text)ORDER BY p.role_name)FROM lajur.eksekutor_perusahaan41 p JOIN pg_roles r ON r.rolname=p.role_name AND r.oid=p.role_oid));"
p=json.loads(run(['exec','-u','postgres',cid,'psql','-X','-qAt','-d','postgres','-c',probe]));assert p['schema']==op.SOURCE_MODULE[1]and p['tables']==212 and p['clients']==0 and len(p['bindings'])==2
att=dict(status='ATTESTED_OWNED_SYNTHETIC_CONTAINER',owner='root',network_mode='none',container_id=cid,image_id=m['image'])
cfg,sql=bundle.prepare('fixture',p['bindings'],source_app_sha='865d386943936c1f9f9f509e7e0f8defe6579076',source_db_sha='be93619a4145be134b2fcfbc198eeed66b53771f',operation=uuid.uuid4().hex,fixture_attestation=att)
previous=os.environ.get('LAJUR_PAYMENT73_OPERATOR_FIXTURE');os.environ['LAJUR_PAYMENT73_OPERATOR_FIXTURE']='SYNTHETIC_CORE_ONLY'
try:op.validate(cfg,sql)
finally:
 if previous is None:os.environ.pop('LAJUR_PAYMENT73_OPERATOR_FIXTURE',None)
 else:os.environ['LAJUR_PAYMENT73_OPERATOR_FIXTURE']=previous
files={n:(ROOT/'rebuild/tools'/n).read_bytes()for n in op.dependencies()};files.update({'payment_correction73_maintenance.py':Path(op.__file__).read_bytes(),'migration0073.sql':sql,'config.json':json.dumps(cfg,indent=2).encode()})
r=dict(status='INTENT_STAGE_ONLY_NO_OPERATION',container=cid,module=op.MODULES[0],operation=cfg['operation'],config_sha256=hashlib.sha256(files['config.json']).hexdigest(),source_file_sha256={n:hashlib.sha256(b).hexdigest()for n,b in files.items()},actual_operation_run=False,beta_changes=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save();prepare='''from pathlib import Path
import json,sys,os
p=json.load(sys.stdin);root=Path('/var/lib/postgresql');assert os.path.ismount(root)
fs=os.statvfs(root);assert fs.f_bavail*fs.f_frsize>=512*1024**2
base=root/'lajur-maintenance';assert not base.exists();base.mkdir(mode=0o700)
(base/'scope.json').write_text(json.dumps(dict(purpose='LAJUR_INTERNAL_MAINTENANCE',version=1,target=dict(kind='fixture',owner='root',container_id=p['container']))));(base/'scope.json').chmod(0o600)
parent=root/'lajur-release-payment73';assert not parent.exists();parent.mkdir(mode=0o700);(parent/'code').mkdir(mode=0o700);(parent/'runs').mkdir(mode=0o700)
print(json.dumps(dict(free_bytes=fs.f_bavail*fs.f_frsize,namespace='PREPARED_PRIVATE_ONLY')))'''
r['scope_capacity']=json.loads(run(['exec','-i','-u','postgres',cid,'/usr/local/bin/python','-B','-c',prepare],json.dumps(dict(container=cid)).encode()));save()
stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as t:
 for n,b in files.items():
  entry=tarfile.TarInfo(n);entry.size=len(b);entry.mode=0o600;entry.uid=entry.gid=999;t.addfile(entry,io.BytesIO(b))
run(['exec','-i','-u','postgres',cid,'tar','-x','--no-same-owner','-C',str(op.CODE)],stream.getvalue());r['phase']='PRIVATE_FILES_COPIED';save()
check='''import sys,json
sys.path.insert(0,'/var/lib/postgresql/lajur-release-payment73/code')
import payment_correction73_maintenance as op
raw=op.private_file('config.json',sys.argv[1]);cfg=json.loads(raw)
for n,h in op.dependencies().items():op.private_file(n,h)
op.private_file('payment_correction73_maintenance.py',cfg['main_sha256']);sql=op.private_file('migration0073.sql',cfg['sql_sha256']);op.validate(cfg,sql)
core,_,_=op.inherited().load_engine();op.inherited().inherited()._shared_namespace(core,cfg)
with core.connect()as c:
 core.physical(c);assert op.state(c,cfg)=='SOURCE72';assert core.system_bindings41(c)==cfg['system_bindings_before'];core.system_security41(c)
print(json.dumps(dict(status='PASS_PRIVATE_STAGE_ONLY_NO_OPERATION',operation=cfg['operation'],checks_before=len(cfg['checks_before']),checks_after=len(cfg['checks_after']))))'''
r['verification']=json.loads(run(['exec','-u','postgres','-e','LAJUR_PAYMENT73_OPERATOR_FIXTURE=SYNTHETIC_CORE_ONLY','-e','PYTHONDONTWRITEBYTECODE=1',cid,'/usr/local/bin/python','-B','-c',check,r['config_sha256']],timeout=40));r['status']=r['verification']['status'];save();print(json.dumps({k:v for k,v in r.items()if k!='source_file_sha256'}))
