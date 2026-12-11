"""Actual ASGI entry points, normal login, no business POST; owned synthetic PG only."""
from pathlib import Path
import hashlib,io,json,subprocess,tarfile
ROOT=Path(__file__).resolve().parents[3]
Q=ROOT/'docs/audit-performa/20261211/phase95'
m=json.loads((ROOT/'docs/qa/direct_return74/FIXTURE74-SOURCE73-perf95snapshot2.json').read_text())
docker=['/usr/local/bin/docker','--context','desktop-linux'];cid=m['container']
meta=json.loads(subprocess.check_output(docker+['inspect',cid]))[0]
assert meta['Config']['Labels']['lajur.operation']==m['operation'] and meta['HostConfig']['NetworkMode']=='none'
out=Q/'READSNAPSHOT95-HTTP-INTEGRITY-FINAL.json';assert not out.exists()
# Reuse already installed native fixture dependencies; no new package/network.
deps=subprocess.check_output(docker+['exec','bcdc46355ddf','tar','-C','/tmp/qa-deps','-cf','-','.'])
subprocess.run(docker+['exec',cid,'mkdir','-p','/tmp/qa-deps'],check=True,capture_output=True)
subprocess.run(docker+['exec','-i',cid,'tar','-C','/tmp/qa-deps','-xf','-'],input=deps,check=True,capture_output=True)
archive=io.BytesIO();pins={}
with tarfile.open(fileobj=archive,mode='w') as tf:
 for p in sorted((ROOT/'rebuild/app').glob('*.py')):
  raw=p.read_bytes();name='app/'+p.name;pins[name]=hashlib.sha256(raw).hexdigest();info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o644;tf.addfile(info,io.BytesIO(raw))
subprocess.run(docker+['exec',cid,'mkdir','-p','/var/lib/postgresql/perf95snapshot-http'],check=True,capture_output=True)
subprocess.run(docker+['exec','-i',cid,'tar','-C','/var/lib/postgresql/perf95snapshot-http','-xf','-'],input=archive.getvalue(),check=True,capture_output=True)
flags=json.loads((ROOT.parent/'lajur-kas-bank61-runtime/pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags']
flags.update(LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1',LAJUR_SUPPLIER_MONEY71_ENABLED='1',LAJUR_SUPPLIER_MONEY71_POSTING='1',LAJUR_PHYSICAL_LOTS72_ENABLED='1',LAJUR_PHYSICAL_LOTS72_POSTING='1',LAJUR_SALES_RETURN74_ENABLED='1',LAJUR_SALES_RETURN74_POSTING='1')
for name in ['BIAYA_DIMUKA','BIAYA_BERULANG','JURNAL_BERULANG','ASET_SUSUT']:flags['LAJUR_'+name+'_RUNNER_ENABLED']='0'
child=r'''import os,sys,json,time,re,hashlib,asyncio
from pathlib import Path
sys.path[:0]=['/tmp/qa-deps','/var/lib/postgresql/perf95snapshot-http']
import psycopg
from psycopg import sql
p=json.load(sys.stdin);a=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text())
os.environ.update(p['flags']);os.environ.update(LAJUR_DB_HOST='lajur-fixture68.railway.internal',LAJUR_DB_NAME='postgres',LAJUR_DB_USER='lajur_pilot_identity',LAJUR_DB_PASSWORD=a['db_passwords']['lajur_pilot_identity'],LAJUR_DB_CA='/tmp/lajur-native68/public-ca.pem',LAJUR_ROLE_PASSWORDS_JSON=json.dumps({k:v for k,v in a['db_passwords'].items() if k in ['lajur_pilot_a','lajur_pilot_b']}),LAJUR_CSRF_SECRET=a['csrf_secret'],RAILWAY_PROJECT_ID='5518c07b-e1c9-4876-ae5c-89ac304ca476',RAILWAY_ENVIRONMENT_ID='d88245f4-e0cc-4040-83ea-4ea6406ff50b',LAJUR_DB_SERVICE_ID='83038144-9a2f-47f7-9644-7346cea62ea6')
from html.parser import HTMLParser
class Alerts(HTMLParser):
 def __init__(self):super().__init__();self.visible=[]
 def handle_starttag(self,tag,attrs):
  attrs=dict(attrs)
  if attrs.get('role')=='alert' and 'hidden'not in attrs:self.visible.append((tag,attrs.get('id')))
from starlette.testclient import TestClient
from app.main import app
from app.read_snapshot95 import ReadSnapshot
from app.health_catalogue import _key
cache_counts={'hits':0,'metadata_reads':0}
original_execute=ReadSnapshot.execute
def observed_execute(self,q,params=None,**kwargs):
 key=_key(q,params)
 if key in self.allowed:
  cache_counts['metadata_reads']+=1
  if key in self.rows:cache_counts['hits']+=1
 return original_execute(self,q,params,**kwargs)
ReadSnapshot.execute=observed_execute
from app import aset_gate62 as gate,financial_startup74 as f

def fingerprint():
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres') as c:
  c.execute('SET TRANSACTION READ ONLY');facts={}
  # Authentication sessions/attempts legitimately change on normal login.
  for (table,) in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur' AND tablename NOT IN('sesi','percobaan_login') ORDER BY tablename"):
   rows=c.execute(sql.SQL('SELECT to_jsonb(t)::text FROM lajur.{} t ORDER BY to_jsonb(t)::text').format(sql.Identifier(table))).fetchall()
   facts[table]=dict(rows=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
  balance=c.execute("SELECT count(*)FILTER(WHERE d<>k)FROM(SELECT jurnal_id,sum(debit)d,sum(kredit)k FROM lajur.baris_jurnal GROUP BY jurnal_id)x").fetchone()[0]
  cross=c.execute('SELECT count(*)FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON j.id=b.jurnal_id WHERE b.perusahaan_id<>j.perusahaan_id').fetchone()[0]
  assert balance==cross==0
  return dict(tables=facts,unbalanced=balance,cross_tenant_lines=cross)

def connection(role):
 return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=a['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem')

before=fingerprint();results=[]
with TestClient(app,base_url='https://'+os.environ['LAJUR_PUBLIC_HOST'],follow_redirects=False) as client:
 signed=client.get('/aset-tetap');assert signed.status_code in [401,303]
 login=client.get('/login');assert login.status_code==200
 csrf=re.search(r'name="csrf" value="([^"]+)"',login.text)[1]
 auth=a['web_logins']['a'];r=client.post('/login',data=dict(email=auth['email'],password=auth['password'],csrf=csrf),headers={'origin':str(client.base_url).rstrip('/')});assert r.status_code==303,r.status_code
 companies=client.get('/perusahaan');assert companies.status_code==200
 with connection('lajur_pilot_a') as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY');company=c.execute('SELECT perusahaan_id::text FROM lajur.konteks()').fetchone()[0]
  assert gate.ready(c)
 r=client.post('/perusahaan',data=dict(company=company,csrf=client.cookies.get('lajur_csrf')),headers={'origin':str(client.base_url).rstrip('/')});assert r.status_code==303,r.status_code
 for path,title in [('/aset-tetap','Aset Tetap'),('/pembelian-aset','Pembelian Aset'),('/pembelian','Pembelian'),('/jurnal-umum','Jurnal Umum')]:
  old_hits=cache_counts['hits'];old_reads=cache_counts['metadata_reads'];start=time.perf_counter();r=client.get(path);ms=(time.perf_counter()-start)*1000
  assert r.status_code==200,(path,r.status_code)
  alerts=Alerts();alerts.feed(r.text)
  assert title in r.text and 'Data belum dapat ditampilkan' not in r.text and not alerts.visible,(path,alerts.visible)
  results.append(dict(path=path,status=r.status_code,complete_response_ms=ms,bytes=len(r.content),business_post=False,metadata_cache_hits=cache_counts['hits']-old_hits,metadata_calls=cache_counts['metadata_reads']-old_reads))
 start=time.perf_counter();r=client.get('/health');assert r.status_code==200,(r.status_code,r.text)
 results.append(dict(path='/health',status=200,complete_response_ms=(time.perf_counter()-start)*1000))
 tenants=[]
 for role in ['lajur_pilot_a','lajur_pilot_b']:
  with connection(role) as c:
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
   who=c.execute('SELECT session_user,current_user,perusahaan_id::text FROM lajur.konteks()').fetchone();assert who[0]==who[1]==role
   assert c.execute('SELECT count(*)FROM lajur.jurnal WHERE perusahaan_id::text<>%s',(who[2],)).fetchone()==(0,)
   assert gate.ready(c);tenants.append(dict(role=role,company=who[2],foreign_journals=0))
 assert len({x['company']for x in tenants})==2
async def check_async():
 for role in ['lajur_pilot_a','lajur_pilot_b']:
  async with await psycopg.AsyncConnection.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=a['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem') as c:
   await c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY');assert await gate.async_ready(c)
asyncio.run(check_async());after=fingerprint();assert before==after,'Business table changed during read-only verification'
print(json.dumps(dict(status='PASS_ACTUAL_ASGI_NORMAL_LOGIN_READS_AND_NATIVE_ASYNC',routes=results,tenants=tenants,business_tables_unchanged=len(before['tables']),business_fingerprint_sha256=hashlib.sha256(json.dumps(before,sort_keys=True).encode()).hexdigest(),unbalanced=0,cross_tenant_lines=0,worker_started=False,authentication_posts_only=True,beta_touched=False)))
'''
r=subprocess.run(docker+['exec','-i','-u','postgres',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags)).encode(),capture_output=True,timeout=160)
out.with_suffix('.stderr.log').write_bytes(r.stderr)
if r.returncode:
 out.write_text(json.dumps(dict(status='FAILED_RECONCILE',exit=r.returncode,pins=pins),indent=2)+'\n');print(r.stderr.decode()[-2200:]);raise SystemExit(r.returncode)
result=json.loads(r.stdout);result.update(source_pins=pins,dependencies_archive_sha256=hashlib.sha256(deps).hexdigest(),test_client='real ASGI app; metadata hit-count instrumentation only; no browser/render/network latency claim',full_ci=False)
out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k not in ['source_pins']}))
