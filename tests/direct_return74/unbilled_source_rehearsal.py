"""Inactive source/schema compile under rollback after the UI runtime drained.
No posting, no grants, and no claim of the unfinished return orchestration.
"""
from pathlib import Path
import argparse,json,subprocess,hashlib
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-system1.json').read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION';assert json.loads((Q/'HTTP74-RUNTIME-DRAIN.json').read_text())['status']=='PASS_EXACT_OWNED_RUNTIME_DRAINED';parser=argparse.ArgumentParser();parser.add_argument('--attempt',type=int,default=1);args=parser.parse_args();assert 1<=args.attempt<=9;o=Q/('UNBILLED74-SOURCE-REHEARSAL.json'if args.attempt==1 else f'UNBILLED74-SOURCE-REHEARSAL-v{args.attempt}.json');assert not o.exists();source=W/'backend/migrations/0074_sales_unbilled_return_sources.sql';raw=source.read_text();d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''import sys,json,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
r=dict(status='INTENT_UNBILLED_SOURCE_ROLLBACK',full_ci=False,beta_touched=False,posting_tested=False,genuine_business_role_tested=False)
def facts(c):
 out={}
 for(table,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(table))).fetchall();out[table]=dict(rows=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
 return dict(tables=out,sequences=c.execute("SELECT schemaname,sequencename,start_value,min_value,max_value,increment_by,cycle,cache_size,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall(),functions=c.execute("SELECT md5(jsonb_agg(to_jsonb(p)ORDER BY p.oid)::text)FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace").fetchone()[0],registry=c.execute('SELECT lajur.registri_inti_keuangan74()').fetchone()[0])
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)as c:
 c.execute('BEGIN READ ONLY');assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,);before=facts(c);c.execute('ROLLBACK');r['before']=before
 try:
  c.execute('BEGIN');c.execute("SET LOCAL statement_timeout='20s'");c.execute(sys.argv[1]);c.execute('SET LOCAL ROLE postgres')
  assert c.execute("SELECT NOT EXISTS(SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a WHERE p.pronamespace='lajur'::regnamespace AND p.proname IN('jaga_sumber_retur_pengiriman74','_retur_pengiriman_belum_tagih74','_kuota_pengiriman_belum_tagih74')AND a.grantee<>p.proowner)").fetchone()==(True,)
  assert c.execute("SELECT count(*)FROM pg_constraint WHERE conname IN('item_retur_sumber_pengiriman74','item_retur_pengiriman74','retur_pengiriman_versi74')AND contype='f'").fetchone()==(3,)
  assert c.execute("SELECT count(*)FROM pg_trigger WHERE tgname='sumber_retur_pengiriman74'AND tgdeferrable AND tginitdeferred").fetchone()==(2,)
  count=0
  for t,version in c.execute("SELECT s.perusahaan_id,s.id FROM lajur.versi_pengiriman46 s WHERE s.aksi<>'hapus'AND NOT EXISTS(SELECT FROM lajur.versi_pengiriman46 n WHERE(n.perusahaan_id,n.akar_id)=(s.perusahaan_id,s.akar_id)AND n.revisi>s.revisi)ORDER BY s.perusahaan_id,s.id").fetchall():
   plan=c.execute('SELECT lajur._kuota_pengiriman_belum_tagih74(%s,%s)',(t,version)).fetchone()[0];assert plan['pengiriman46_versi_id']==str(version)and plan['retur_belum_tagih']['jumlah']=='0';count+=1
  r['active_source_capacity_cases']=count
  try:
   with c.transaction():c.execute('SELECT lajur._kuota_pengiriman_belum_tagih74(gen_random_uuid(),gen_random_uuid())')
   raise AssertionError('Unknown source accepted')
  except psycopg.Error as e:assert e.sqlstate=='P0002';r['unknown_source_denied']=True
  c.execute('ROLLBACK')
 except BaseException:
  c.execute('ROLLBACK');raise
 c.execute('BEGIN READ ONLY');after=facts(c);c.execute('ROLLBACK');assert before==after;r.update(status='PASS_INACTIVE_UNBILLED_SOURCE_COMPILE_CAPACITY_ROLLBACK'if count else'PASS_INACTIVE_UNBILLED_SOURCE_SCHEMA_ROLLBACK_ONLY',positive_capacity_tested=count>0,after=after,all_table_rows_sequences_functions_registry_unchanged=True,private_helpers_owner_only=True)
print(json.dumps(r,default=str))
'''
o.write_text(json.dumps(dict(status='INTENT_INACTIVE_UNBILLED_SOURCE_REHEARSAL',source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),operation=m['operation']),indent=2)+'\n');x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child,raw],capture_output=True,text=True,timeout=110);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
if x.returncode:r=dict(status='FAIL_STOP_INACTIVE_UNBILLED_SOURCE_REHEARSAL',exit=x.returncode,error=x.stderr[-2400:])
else:r=json.loads(x.stdout)
r.update(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),operation=m['operation']);o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['before','after']}));raise SystemExit(x.returncode)
