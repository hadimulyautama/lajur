"""Normal synthetic login -> ingress -> signed Rust -> genuine tenant/RLS/TLS.
Only authentication POSTs; no conversion command, preview, grant or DB write.
"""
from pathlib import Path
import json,subprocess,hashlib
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';out=W/'docs/qa/conversion96/HTTP-READONLY.json';
if out.exists():
 assert json.loads(out.read_text())['status']=='FAIL_READONLY_HTTP'
 out.rename(out.with_name('HTTP-READONLY-attempt'+str(len(list(out.parent.glob('HTTP-READONLY-attempt*')))+1)+'.json'))
m=json.loads((Q/'FIXTURE74-SOURCE73-conversion96.json').read_text());runtime=json.loads((Q/'HTTP96-RUNTIME-RESUME2.json').read_text());assert runtime['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING'and runtime['container']==m['container'];d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''from pathlib import Path
import sys,json,re,http.client,hashlib
sys.path.insert(0,'/tmp/qa-deps');import httpx,psycopg
from psycopg import sql
p=json.load(sys.stdin);auth=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text());rows=[]
def facts():
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
  c.execute('SET TRANSACTION READ ONLY');tables={}
  for(name,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'AND tablename NOT IN('sesi','percobaan_login')ORDER BY tablename"):
   data=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall();tables[name]=hashlib.sha256(json.dumps(data,separators=(',',':')).encode()).hexdigest()
  return tables
class LocalOnly(httpx.BaseTransport):
 def handle_request(self,request):
  assert request.url.host=='kas-bank-fixture.up.railway.app'and request.url.scheme=='https'
  path=request.url.raw_path.decode();assert request.method=='GET'or request.method=='POST'and path in('/login','/perusahaan'), 'Business POST forbidden'
  c=http.client.HTTPConnection('127.0.0.1',p['port'],timeout=18)
  try:
   c.request(request.method,path,request.read(),headers=dict(request.headers)|{'X-Forwarded-Proto':'https','Origin':'https://kas-bank-fixture.up.railway.app'});r=c.getresponse();body=r.read(2097153);assert len(body)<2097152
   rows.append(dict(method=request.method,path=path,status=r.status));return httpx.Response(r.status,headers=r.getheaders(),content=body,request=request)
  finally:c.close()
def hidden(html):return re.search(r'name="csrf" value="([^"]+)"',html).group(1)
base='https://kas-bank-fixture.up.railway.app';prefix='/api/v1/inventory/lot-conversions';before=facts();companies=[];results=[]
for who in ['a','b']:
 with httpx.Client(transport=LocalOnly(),base_url=base,follow_redirects=False)as client:
  r=client.get('/login');assert r.status_code==200
  login=auth['web_logins'][who];r=client.post('/login',data=dict(email=login['email'],password=login['password'],csrf=hidden(r.text)));assert r.status_code==303
  r=client.get('/perusahaan');assert r.status_code==200
  company={'a':'831c5c06-9595-4019-b496-bf1d363050a6','b':'e8a9c4cc-20cb-4bf4-b88d-1e5abed33884'}[who]
  r=client.post('/perusahaan',data=dict(company=company,csrf=hidden(r.text)));assert r.status_code==303
  r=client.get('/manufaktur/konversi/baru');assert r.status_code==200 and 'id="lajur-lot-conversion"'in r.text and 'clip-path:inset(50%)'in r.text
  h={'X-Lajur-Company':company};r=client.get(prefix+'/bootstrap',headers=h);assert r.status_code==200,(who,'bootstrap',r.status_code);session=r.json();assert session['company_id']==company;companies.append(company)
  counts={}
  for kind in ['warehouses','formulas','products','accounts','documents']:
   r=client.get(prefix+'/'+kind,params=dict(q='',page=1,per_page=20),headers=h);assert r.status_code==200,(who,kind,r.status_code,r.text[:160]);v=r.json();assert v['pagination']['page']==1 and len(v['items'])<=20;counts[kind]=len(v['items'])
   if kind in ['warehouses','formulas','products','accounts']:assert all(isinstance(x['value'],str)and isinstance(x['label'],str)for x in v['items'])
   if kind=='formulas'and v['items']:
    r=client.get(prefix+'/formulas/'+v['items'][0]['value'],headers=h);assert r.status_code==200;assert r.json()['product']['value']==v['items'][0]['value']
  foreign='e8a9c4cc-20cb-4bf4-b88d-1e5abed33884'if who=='a'else'831c5c06-9595-4019-b496-bf1d363050a6'
  r=client.get(prefix+'/warehouses',headers={'X-Lajur-Company':foreign});assert r.status_code==409
  r=client.get(prefix+'/warehouses');assert r.status_code==409
  results.append(dict(role=who,normal_login=True,company_selected=True,shell=200,bootstrap=200,choices=counts,cross_tenant_header=409,missing_company=409))
after=facts();assert before==after
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 c.execute('SET TRANSACTION READ ONLY');registry=c.execute('SELECT lajur.registri_lot_fisik72()').fetchone()[0];assert registry=='12cb15cffbc9618109742d7a35491b84011f7e48bbb08a735bb84839a73aa0fc'
 assert c.execute('SELECT count(*)FROM(SELECT jurnal_id FROM lajur.baris_jurnal GROUP BY jurnal_id HAVING sum(debit)<>sum(kredit))q').fetchone()==(0,)
print(json.dumps(dict(status='VERIFIED_HTTP_GENUINE_TENANT_CHOICES',cases=results,requests=rows,business_tables_unchanged=len(before),business_fingerprint=hashlib.sha256(json.dumps(before,sort_keys=True).encode()).hexdigest(),registry=registry,unbalanced_journals=0,business_posts=0,workers_enabled=False,full_ci=False,beta_touched=False)))
'''
out.write_text(json.dumps(dict(status='INTENT_READONLY_HTTP',operation=m['operation']))+'\n')
p=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(port=runtime['port'])),text=True,capture_output=True,timeout=160);out.with_suffix('.stderr.log').write_text(p.stderr)
if p.returncode:
 out.write_text(json.dumps(dict(status='FAIL_READONLY_HTTP',exit=p.returncode),indent=2)+'\n');print(p.stderr[-2200:]);raise SystemExit(p.returncode)
r=json.loads(p.stdout);r.update(operation=m['operation'],source_sha256=runtime['source_sha256']);out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['requests']}))
