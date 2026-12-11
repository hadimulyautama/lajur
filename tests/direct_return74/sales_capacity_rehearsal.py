"""Compile the inactive source/detail/capacity bridge in one disposable rollback.
Not an end-to-end return, financial posting or release proof.
"""
from pathlib import Path
import argparse, hashlib, json, subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74'
p=argparse.ArgumentParser();p.add_argument('--attempt',type=int,default=1);a=p.parse_args();assert 1<=a.attempt<=9
out=Q/f'UNBILLED74-CAPACITY-REHEARSAL-v{a.attempt}.json';assert not out.exists()
m=json.loads((Q/'FIXTURE74-SOURCE73-unbilled1.json').read_text());assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0]
assert meta['Config']['Labels']['lajur.operation']==m['operation'] and meta['HostConfig']['NetworkMode']=='none'
names=['0074_sales_unbilled_return_sources.sql','0074_sales_return_details.sql','0074_sales_return_capacity.sql','0074_sales_return_source_adapter.sql','0074_sales_return_planner.sql']
fragments={n:(W/'backend/migrations'/n).read_text() for n in names}
pins={n:hashlib.sha256(s.encode()).hexdigest() for n,s in fragments.items()}
child=r'''import sys,json,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
payload=json.load(sys.stdin)
r=dict(status='INTENT_SCHEMA_CAPACITY_ROLLBACK_ONLY',posting_tested=False,full_ci=False,beta_touched=False,checks=[])
def facts(c):
 tables={}
 for(table,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(table))).fetchall()
  tables[table]=dict(rows=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
 return dict(tables=tables,sequences=c.execute("SELECT schemaname,sequencename,start_value,min_value,max_value,increment_by,cycle,cache_size,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall(),functions=c.execute("SELECT md5(jsonb_agg(to_jsonb(p)ORDER BY p.oid)::text)FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace").fetchone()[0],registry=c.execute('SELECT lajur.registri_koreksi_pembayaran73()').fetchone()[0])
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)as c:
 c.execute('BEGIN READ ONLY');assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,)
 before=facts(c);c.execute('ROLLBACK');r['before']=before
 try:
  c.execute('BEGIN');c.execute("SET LOCAL statement_timeout='20s'")
  for name,source in payload['fragments'].items():c.execute(source);r['checks'].append('compiled:'+name)
  c.execute('SET LOCAL ROLE postgres')
  assert c.execute("SELECT NOT EXISTS(SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a WHERE p.pronamespace='lajur'::regnamespace AND p.proname IN('jaga_sumber_retur_pengiriman74','_retur_pengiriman_belum_tagih74','_kuota_pengiriman_belum_tagih74')AND a.grantee<>p.proowner)").fetchone()==(True,)
  r['checks'].append('new-helpers-owner-only')
  for table in ('retur_penjualan47','item_retur_penjualan47'):
   assert c.execute(sql.SQL("SELECT (to_jsonb(jsonb_populate_record(NULL::lajur.{},'{{\"kurang_belum_tagih_minor\":0}}'::jsonb))->>'kurang_belum_tagih_minor')::bigint").format(sql.Identifier(table))).fetchone()==(0,)
  r['checks'].append('legacy-expected-record-explicit-zero')
  # Empty operational fixture is honest: this exercises SQL binding and empty
  # order aggregation; it cannot prove a positive return or invoice capacity.
  tenants=[x[0] for x in c.execute('SELECT DISTINCT perusahaan_id FROM lajur.prinsipal ORDER BY perusahaan_id')]
  assert len(tenants)==2
  for t in tenants:
   assert c.execute('SELECT lajur._frontier_pesanan54(%s,gen_random_uuid()),lajur._belum_tagih_pesanan54(%s,gen_random_uuid(),NULL::bigint,NULL::uuid,NULL::bigint)',(t,t)).fetchone()==(1,0)
   empty=c.execute('SELECT lajur._retur_pengiriman_belum_tagih74(%s,gen_random_uuid())',(t,)).fetchone()[0]
   assert all(str(empty[k])=='0' for k in ('jumlah','jumlah_dasar','neto_minor','ppn_minor','hpp_minor'))
  r['checks'].append('two-tenant-empty-reader-binding-only')
  c.execute('ROLLBACK')
 except BaseException:
  c.execute('ROLLBACK');raise
 c.execute('BEGIN READ ONLY');after=facts(c);c.execute('ROLLBACK');assert before==after
 r.update(status='PASS_INACTIVE_SALES_CAPACITY_SCHEMA_ROLLBACK_ONLY',after=after,all_rows_sequences_functions_registry_unchanged=True,positive_source_tested=False)
print(json.dumps(r,default=str))
'''
out.write_text(json.dumps(dict(status='INTENT_OWNED_REHEARSAL',operation=m['operation'],pins=pins),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(fragments=fragments)),capture_output=True,text=True,timeout=100)
out.with_suffix('.stdout.log').write_text(x.stdout);out.with_suffix('.stderr.log').write_text(x.stderr)
r=json.loads(x.stdout) if x.returncode==0 else dict(status='FAIL_STOP_SCHEMA_REHEARSAL',exit=x.returncode,error=x.stderr[-2800:])
r.update(operation=m['operation'],pins=pins);out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items() if k not in ('before','after')}));raise SystemExit(x.returncode)
