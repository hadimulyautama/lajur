"""Read-only recovery: fresh-cluster role OIDs already equal, no remap needed."""
import json,subprocess,sys
from pathlib import Path
sys.path[:0]=[str(Path(__file__).resolve().parents[2]/'rebuild/tools')]
import package72_maintenance as op
core,_,_=op.inherited().load_engine();F=Path(__file__).resolve().parents[2]/'docs/qa/paket-pemasok-lot71'
r=json.loads((F/'PACKAGE72-EXACT500-SOURCE70-FIXTURE.json').read_text());out=F/'PACKAGE72-EXACT500-SOURCE70-RECONCILED.json';assert not out.exists()
code='''import json,sys,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
p=json.load(sys.stdin)
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 c.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
 c.execute("SET LOCAL TimeZone='UTC'")
 facts={}
 for(table,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(t)::text FROM lajur.{} t ORDER BY to_jsonb(t)::text').format(sql.Identifier(table))).fetchall();facts[table]=dict(rows=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
 seq={name:c.execute(sql.SQL('SELECT last_value,is_called FROM lajur.{}').format(sql.Identifier(name))).fetchone()for name in p['sequences']}
 metadata={k:c.execute(q).fetchall()for k,q in p['queries'].items()}
 bindings=c.execute("SELECT p.role_name::text,p.role_oid::bigint,r.oid::bigint FROM lajur.prinsipal p JOIN pg_roles r ON r.rolname=p.role_name UNION ALL SELECT p.role_name::text,p.role_oid::bigint,r.oid::bigint FROM lajur.eksekutor_perusahaan41 p JOIN pg_roles r ON r.rolname=p.role_name ORDER BY 1").fetchall()
 c.execute('ROLLBACK')
print(json.dumps(dict(facts=facts,sequences=seq,metadata=metadata,bindings=bindings),default=str))
'''
d=['/usr/local/bin/docker','--context','desktop-linux'];values={}
for name,cid in [('source',r['source_container']),('restored',r['container'])]:
 p=subprocess.run(d+['exec','-i','-u','postgres',cid,'/usr/local/bin/python','-B','-c',code],input=json.dumps(dict(queries=core.QUERIES,sequences=sorted(op.shared.SEQUENCES))).encode(),capture_output=True,timeout=30)
 if p.returncode:raise RuntimeError(p.stderr.decode()[-1400:])
 values[name]=json.loads(p.stdout)
a,b=values.values();assert a==b and len(b['facts'])==200 and len(b['sequences'])==4 and all(x[1]==x[2]for x in b['bindings'])
for v in values.values():assert op.shared.metadata_digest(v['metadata'])==op.SOURCE_METADATA
out.write_text(json.dumps(dict(status='PASS_EXACT500_SYNTHETIC70_RESTORE_IDENTICAL_NO_REMAP',container=r['container'],source_container=r['source_container'],source_metadata=op.SOURCE_METADATA,all200_tables_identical=True,all4_sequences_identical=True,bindings_identical=True,new_system_audit_rows=0,old_provision_failed_transaction_rolled_back=True,snapshots=values,old_receipt='PACKAGE72-EXACT500-SOURCE70-FIXTURE.json',financial_writes=False,beta_changes=False),indent=2)+'\n')
print('PASS restored source70: all200tables,4sequences,metadata76ce and roleOIDs identical; no remap needed')
