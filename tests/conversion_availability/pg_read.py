"""Owned native synthetic fixture only. Real principals + verify-full TLS.
The draft read extension is not a deployed/numbered migration.
"""
from pathlib import Path
import json,subprocess,hashlib
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/conversion-availability';D=['/usr/local/bin/docker','--context','desktop-linux']
m=json.loads((W/'docs/qa/direct_return74/FIXTURE74-SOURCE73-availability-des11.json').read_text());cid=m['container']
meta=json.loads(subprocess.check_output(D+['inspect',cid]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
out=Q/'PG-READ.json';assert not out.exists(),'Read the receipt before retrying an uncertain operation'
sql=(W/'backend/migrations/pending_conversion_availability.sql').read_text();r=dict(status='INTENT_DRAFT_READ_FIXTURE',container=cid,operation=m['operation'],sql_sha256=hashlib.sha256(sql.encode()).hexdigest(),beta_touched=False,full_ci=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save()
child=r'''from pathlib import Path
import sys,json,hashlib,time
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
from psycopg import sql
p=json.load(sys.stdin);auth=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text())
def facts(c):
 result={}
 for(table,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(t)::text FROM lajur.{} t ORDER BY to_jsonb(t)::text').format(sql.Identifier(table))).fetchall()
  result[table]=dict(rows=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
 return result
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 before=facts(c);pins=c.execute('SELECT lajur.registri_lot_fisik72(),lajur.registri_inti_keuangan74()').fetchone()
 assert c.execute("SELECT to_regprocedure('lajur.baca_kesiapan_konversi(text,jsonb)')IS NOT NULL").fetchone()==(True,)
 # Resume reads only: prior DDL succeeded; do not repeat installation.
 import re
 expected=re.search(r'CREATE FUNCTION lajur.baca_kesiapan_konversi.*?AS \$\$(.*?)\$\$;',p['sql'],re.S).group(1)
 assert c.execute("SELECT prosrc FROM pg_proc WHERE oid='lajur.baca_kesiapan_konversi(text,jsonb)'::regprocedure").fetchone()[0]==expected
 after=facts(c);assert before==after
 assert c.execute('SELECT lajur.registri_lot_fisik72(),lajur.registri_inti_keuangan74()').fetchone()==pins
report=dict(ddl_business_facts_unchanged=True,tables=len(before),canonical_registries_unchanged=True,cases=[],timing_sql_ms=[])
for role in ['lajur_pilot_a','lajur_pilot_b']:
 with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem')as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
  who=c.execute('SELECT session_user,current_user,k.perusahaan_id::text,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())FROM lajur.konteks()k').fetchone();assert who[:2]==(role,role)and who[3]
  company=who[2];f=c.execute("SELECT lajur.baca_konversi_lot72('formulas',%s)",(Jsonb(dict(company_id=company,q='',page=1,per_page=20)),)).fetchone()[0]['items']
  g=c.execute("SELECT lajur.baca_konversi_lot72('warehouses',%s)",(Jsonb(dict(company_id=company,q='',page=1,per_page=20)),)).fetchone()[0]['items']
  if not f or not g:
   assert role=='lajur_pilot_b' and not f and not g
   q=report['cases'][0]['query']
   try:
    with c.transaction():c.execute("SELECT lajur.baca_kesiapan_konversi('summary',%s)",(Jsonb(q),))
   except psycopg.errors.InsufficientPrivilege:pass
   else:raise AssertionError('empty tenant borrowed A source')
   report['cases'].append(dict(role=role,company=company,tls=True,empty_tenant_does_not_borrow_source=True));continue
  formula=c.execute("SELECT lajur.baca_konversi_lot72('formula',%s)",(Jsonb(dict(company_id=company,id=f[0]['value'])),)).fetchone()[0]
  date=c.execute("SELECT (CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date::text").fetchone()[0]
  q=dict(company_id=company,warehouse_id=g[0]['value'],date=date,manufactured_product_id=f[0]['value'],formula_revision=formula['revision'],product_id=None,q='',page=1,per_page=20)
  started=time.monotonic();v=c.execute("SELECT lajur.baca_kesiapan_konversi('summary',%s)",(Jsonb(q),)).fetchone()[0];elapsed=(time.monotonic()-started)*1000
  assert len(v['materials'])==len(formula['materials'])and v['context']['date']==date
  for material in v['materials']:
   if material['state']=='ready':
    qty=c.execute('SELECT coalesce(sum(perubahan_jumlah),0)::text FROM lajur.peristiwa_stok WHERE perusahaan_id=%s AND gudang_id=%s AND produk_id=%s AND tanggal<=%s',(company,q['warehouse_id'],material['product_id'],date)).fetchone()[0]
    from decimal import Decimal
    assert Decimal(qty)==Decimal(material['available_quantity_base'])
    lotq={**q,'product_id':material['product_id']};page=c.execute("SELECT lajur.baca_kesiapan_konversi('lots',%s)",(Jsonb(lotq),)).fetchone()[0]
    assert len(page['items'])<=20
  report['cases'].append(dict(role=role,query=q,context=v['context'],snapshot=v,server_formula=formula,tls=True,first_page_only_response=True))
  report['timing_sql_ms'].append(round(elapsed,3))
  future={**q,'date':'9999-12-31'};held=c.execute("SELECT lajur.baca_kesiapan_konversi('summary',%s)",(Jsonb(future),)).fetchone()[0]
  assert all(x['state']=='blocked'and x['available_quantity_base']is None for x in held['materials'])
  try:
   with c.transaction():c.execute("SELECT lajur.baca_kesiapan_konversi('summary',%s)",(Jsonb({**q,'company_id':'00000000-1111-4111-8111-111111111111'}),))
  except psycopg.errors.InsufficientPrivilege:pass
  else:raise AssertionError('cross-company accepted')
  report['registry']=c.execute('SELECT lajur.registri_kesiapan_konversi()').fetchone()[0]
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 assert facts(c)==before
report.update(status='PASS_DATED_READ_DRAFT_NATIVE_ONLY',business_facts_unchanged=True,write_requests=0)
print(json.dumps(report))
'''
p=subprocess.run(D+['exec','-i','-u','postgres',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(sql=sql)),text=True,capture_output=True,timeout=100)
if p.returncode:
 r.update(status='FAIL_STOP_RECONCILE',exit=p.returncode,error=p.stderr[-2500:]);save();print(r['error']);raise SystemExit(p.returncode)
r.update(json.loads(p.stdout));save();print(json.dumps({k:v for k,v in r.items()if k not in ['cases','error']}))
