"""Actual principal A/B readiness of reader70 on clean schema69, no writer."""
from pathlib import Path
import hashlib,io,json,subprocess,tarfile
W=Path(__file__).resolve().parents[3];R=W/'docs/qa/dp-pembelian86';out=R/'READER70-WIB-ON69.json';assert not out.exists();cid='bcdc46355ddf8e00217f743693921426985c7c358b04f174887efdb72be5d42b';dest='/tmp/lajur-reader70-on69-611eb2aec3fb'
files={'app/'+p.name:p.read_bytes()for p in(W/'rebuild/app').glob('*.py')};pins={n:hashlib.sha256(b).hexdigest()for n,b in files.items()};stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as t:
 for n,b in files.items():
  m=tarfile.TarInfo(n);m.size=len(b);m.mode=0o644;t.addfile(m,io.BytesIO(b))
D=['/usr/local/bin/docker','--context','desktop-linux'];subprocess.run(D+['exec',cid,'mkdir','-m','755',dest],check=True,capture_output=True,timeout=5);subprocess.run(D+['exec','-i',cid,'tar','-C',dest,'-xf','-'],input=stream.getvalue(),check=True,capture_output=True,timeout=15)
child='''import sys,asyncio,json
from pathlib import Path
sys.path[:0]=['/tmp/qa-deps','/tmp/lajur-reader70-on69-611eb2aec3fb']
import psycopg
from app import purchasing_startup69 as before,advances_startup70 as successor
auth=json.loads(Path('/tmp/lajur-native68/runtime/auth.private.json').read_text())
class Checked:
 def __init__(self,c):self.c=c;self.queries=[]
 async def execute(self,q,p=None):
  assert 'FROM lajur.migrasi_modul'not in q;self.queries.append(q);return await self.c.execute(q,p)
async def main():
 result={}
 assert successor.MIGRATION_SHA=='611eb2aec3fb8507c195f94301559b3dcd052b437e4bac1b755385105045872f'
 for role in ['lajur_pilot_a','lajur_pilot_b']:
  async with await psycopg.AsyncConnection.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='lajur_dp70_calibration_readerfix2',user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem')as c:
   await c.execute('SET TRANSACTION READ ONLY')
   assert await(await c.execute('SELECT session_user::text,current_user::text,lajur.registri_penyelesaian69()')).fetchone()==(role,role,before.MIGRATION_SHA)
   wrapped=Checked(c);assert await before.async_ready(wrapped)
   assert successor.REGISTRY not in wrapped.queries
   result[role]=dict(ready=True,query_count=len(wrapped.queries),future_registry_called=False,private_marker_selects=0,ssl_in_use=c.pgconn.ssl_in_use)
 return dict(status='PASS_ACTUAL_READER70_ON69_PRINCIPALS_AB',results=result,business_writes=0)
print(json.dumps(asyncio.run(main())))
'''
x=subprocess.run(D+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],capture_output=True,text=True,timeout=35)
r=dict(status='PASS'if x.returncode==0 else'STOP_RECONCILE',exit_code=x.returncode,result=json.loads(x.stdout)if x.returncode==0 else None,error=x.stderr[-1800:]if x.returncode else None,source_manifest_sha256=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest());out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));raise SystemExit(x.returncode)
