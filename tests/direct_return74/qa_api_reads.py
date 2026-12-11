"""New adapter read/binding QA, no replay of old financial writes."""
from pathlib import Path
import json,hashlib,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-api1.json').read_text());assert m['status']=='ACTIVE_API74_PRIVATE_DDL_PIN_HOLD';o=Q/'API74-READS.json';assert not o.exists()
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
source=json.loads((Q/'UNBILLED74-SOURCE-JOURNEY-v3.json').read_text());life=json.loads((Q/'UNBILLED74-CORRECTION-SCENARIO.json').read_text())
child=r'''from pathlib import Path
import sys,json,hashlib,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
p=json.load(sys.stdin);root=Path('/var/lib/postgresql/return74-bootstrap');out=root/'api-reads.json';assert not out.exists();auth=json.loads((root/'auth.private.json').read_text());r=dict(status='INTENT_PRIVATE_API_READS',steps={},full_ci=False,beta_touched=False,financial_write=False)
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def actor(who='a'):return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_'+who,password=auth['db_passwords']['lajur_pilot_'+who],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',autocommit=True)
def facts():
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
  c.execute('SET TRANSACTION READ ONLY');tables={}
  for(name,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
   rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall();tables[name]=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()
  return dict(tables=tables,sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall(),registry=c.execute('SELECT lajur.registri_koreksi_pembayaran73()').fetchone()[0])
def read(label,kind,who='a',**kw):
 with actor(who)as c:
  c.execute('BEGIN READ ONLY');company=c.execute('SELECT perusahaan_id::text FROM lajur.konteks()').fetchone()[0]
  query=dict(company_id=company,id=None,excluding_document=None,selected=None,q='',status=None,page=1,per_page=10,**{})
  query.update(kw);value=c.execute("SELECT lajur.permintaan_penjualan56('baca_retur_api74',%s)",(Jsonb(dict(kind=kind,query=query)),)).fetchone()[0]
  assert value['kind']=='object';c.execute('ROLLBACK');r['steps'][label]=value['data'];save();return value['data']
def reject(label,kind,who='a',**kw):
 try:read(label,kind,who,**kw);raise AssertionError('Accepted wrong source')
 except psycopg.Error as e:assert e.sqlstate in('P0002','P0003','42501','22023');r['steps'][label]=dict(sqlstate=e.sqlstate,message=e.diag.message_primary);save()
save()
try:
 before=facts();r['before']=before;save()
 ids=p['source']['ids'];sj=ids['shipment'];doc=p['document']
 v=read('source','source',id=sj);assert v['summary']['source']['document_id']==sj and v['current_capacity']['quantity_available']=='4'
 rows=read('sources','sources');assert len(rows['items'])<=10 and any(v['source']['document_id']==sj for v in rows['items'])
 rows=read('documents','documents');assert len(rows['items'])<=10 and all(v['customer']['label']!='Nama pelanggan sumber belum tersedia'for v in rows['items'])
 v=read('deleted_detail','document',id=doc);assert v['document']['summary']['status']=='deleted'and v['document']['input']['items'][0]['quantity']=='2'and not v['actions']['update']['allowed']
 v=read('history','history',id=doc);assert v['pagination']['total']==3 and len(v['items'])==3 and all(v['journal']for v in v['items'])
 read('warehouses','choices');reject('other_tenant_source','source','b',id=sj);reject('other_tenant_detail','document','b',id=doc);reject('other_tenant_history','history','b',id=doc)
 reject('inactive_exclusion','source',id=sj,excluding_document=doc);reject('query_override','document',id=doc,q='unexpected')
 after=facts();assert before==after;r.update(status='PASS_ACTUAL_GENUINE_API_READS_READ_ONLY',after=after,all_rows_sequences_registry_unchanged=True);save();print(json.dumps({k:v for k,v in r.items()if k not in ['steps','before','after']}))
except BaseException as e:r.update(status='FAIL_STOP_API_READ_BINDING',error_type=type(e).__name__,error=str(e));save();raise
'''
o.write_text(json.dumps(dict(status='INTENT_PRIVATE_API_READS',operation=m['operation']),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(source=source,document=life['document_id'])),capture_output=True,text=True,timeout=100)
o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr);read=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/api-reads.json'],capture_output=True,text=True,timeout=10);r=json.loads(read.stdout);r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['steps','before','after']}));raise SystemExit(x.returncode)
