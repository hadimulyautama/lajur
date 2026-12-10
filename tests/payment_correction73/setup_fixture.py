"""One disposable clone of exact synthetic72. Never seed or touch a hosted DB."""
import json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OLD=ROOT.parent/'lajur-pemasok-lot-des9'
sys.path.insert(0,str(OLD/'tests/supplier_money71'))
from lot72_client import Client
from native_client import DOCKER,literal
c=Client();m=c.manifest;assert m['module'][1]=='12cb15cffbc9618109742d7a35491b84011f7e48bbb08a735bb84839a73aa0fc'
assert m['container']=='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
assert subprocess.check_output(DOCKER+['inspect','--format','{{.HostConfig.NetworkMode}}',m['container']]).strip()==b'none'
generation=2 if sys.argv[1:]==['--generation','2']else 1
assert not sys.argv[1:]or generation==2
out=ROOT/'docs/qa/payment_correction73'/('FIXTURE-v2.json'if generation==2 else'FIXTURE.json');out.parent.mkdir(parents=True,exist_ok=True);assert not out.exists(),'Reconcile existing fixture intent before repeating'
name='uji_lajur_payment73_12cb15cf_v'+str(generation);assert name.startswith('uji_lajur_payment73_')
def owner(db,sql):return subprocess.run(DOCKER+['exec','-i','-u','postgres',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',db],input=sql,text=True,capture_output=True,timeout=30)
pre=owner('postgres',"SELECT jsonb_build_object('exists',EXISTS(SELECT FROM pg_database WHERE datname="+literal(name)+"),'source_clients',(SELECT count(*)FROM pg_stat_activity WHERE datname="+literal(m['database'])+"AND backend_type='client backend'));")
assert pre.returncode==0;check=json.loads(pre.stdout);assert check==dict(exists=False,source_clients=0)
r=dict(generation=generation,purpose='Clean journal-provenance contract; preserve v1 evidence'if generation==2 else'First private prototype',status='INTENT_CREATE_SYNTHETIC_CLONE_ONCE',container=m['container'],source_database=m['database'],database=name,source_module=m['module'],network='none',financial_seeded=False,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save();q=owner('postgres','CREATE DATABASE "'+name+'" TEMPLATE "'+m['database']+'";');r.update(create_exit=q.returncode,create_error=q.stderr);save();assert q.returncode==0,q.stderr
q=owner(name,"SELECT jsonb_build_object('database',current_database(),'schema',lajur.registri_lot_fisik72(),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'));")
assert q.returncode==0;qv=json.loads(q.stdout);assert qv['database']==name and qv['schema']==m['module'][1]and qv['tables']==212
r.update(status='PASS_DISPOSABLE_CLONE_EXACT72',observed=qv);save();
if generation==2:
 pointer=out.with_name('FIXTURE-CURRENT.json');assert not pointer.exists();pointer.write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps(dict(status=r['status'],database=name,tables=212,source_unchanged=True)))
