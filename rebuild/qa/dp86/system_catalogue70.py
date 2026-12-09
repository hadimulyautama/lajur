"""Read-only real-principal69/70 and startup contract delta; no role mutation."""
from pathlib import Path
import subprocess,json,hashlib
W=Path(__file__).resolve().parents[3];out=W/'docs/qa/dp-pembelian86/SYSTEM70-CATALOGUE-AFTER.json';assert not out.exists()
source=(W/'rebuild/app/aset_gate62.py').read_text()
child="""import sys,json,types
from pathlib import Path
p=json.load(sys.stdin);sys.path[:0]=['/tmp/qa-deps',p['source_path']]
import psycopg,app
m=types.ModuleType('app.aset_gate62');m.__package__='app';exec(compile(p['source'],'<exact candidate aset_gate62>','exec'),m.__dict__);sys.modules['app.aset_gate62']=m;app.aset_gate62=m
from app import rekonsiliasi_bank_gate as bank,otomasi_perusahaan_startup41 as system
cred=json.loads(Path('/tmp/lajur-native68/runtime/auth.private.json').read_text())['db_passwords'];results=[]
import os
assert os.getuid()==0
class Checked:
 def __init__(self,c):self.c=c;self.queries=[]
 def execute(self,q,args=None):
  assert 'FROM lajur.migrasi_modul'not in q,'Public path queried private marker';self.queries.append(q);return self.c.execute(q,args)
for role in ['lajur_pilot_a','lajur_pilot_b']:
 with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname=p['database'],user=role,password=cred[role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem')as raw:
  raw.execute('SET TRANSACTION READ ONLY');c=Checked(raw);observed=c.execute(system.CATALOG).fetchone()[0];actual=m.system_catalogue(c)
  assert actual==observed==p['expected'];assert raw.pgconn.ssl_in_use
  results.append(dict(role=role,system_catalogue=actual,query_count=len(c.queries),private_marker_selects=0,tls=True))
os.setgroups([]);os.setgid(999);os.setuid(999)
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname=p['database'])as c:
 c.execute('SET TRANSACTION READ ONLY');assert bank.expected_system_catalogue(c)==p['expected']
print(json.dumps(dict(status='PASS_SYSTEM_CATALOGUE_PUBLIC_PRINCIPALS_AND_STARTUP',database=p['database'],results=results,startup_digest=p['expected'],business_writes=0)))
"""
results=[]
for cid,db,src,expected in [('bcdc46355ddf8e00217f743693921426985c7c358b04f174887efdb72be5d42b','lajur_dp70_calibration_wib','/tmp/lajur-reader70-on69-611eb2aec3fb','3e8970110912ce772f1f7f0370c0743e5ea1fb51160a15245c91154df4612d96'),('541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5','lajur_dp70_runtime_final','/app','8add294bfb6016afb5ff7ea1e0ea48a3861ece4125e52dc1a17c0613e90e206c')]:
 x=subprocess.run(['/usr/local/bin/docker','--context','desktop-linux','exec','-i',cid,'python','-B','-c',child],input=json.dumps(dict(source=source,database=db,source_path=src,expected=expected)),capture_output=True,text=True,timeout=25);assert x.returncode==0,x.stderr[-1200:];results.append(json.loads(x.stdout))
r=dict(status='PASS_NATIVE_SYSTEM_CATALOGUE_69_AND70',source_sha256=hashlib.sha256(source.encode()).hexdigest(),results=results,financial_writes=0,role_mutations=0);out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(dict(status=r['status'],databases=2,real_principal_checks=4,startup_checks=2,private_marker_selects_public=0,business_writes=0)))
