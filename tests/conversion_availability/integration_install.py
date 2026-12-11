"""Formal installer compatibility/idempotency on the already-owned synthetic DB."""
from pathlib import Path
import hashlib, json, subprocess, sys
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/conversion-availability'
sys.path.insert(0,str(W/'rebuild/tools'))
from conversion_availability_bundle import migration,REGISTRY_SHA
D=['/usr/local/bin/docker','--context','desktop-linux']
m=json.loads((W/'docs/qa/direct_return74/FIXTURE74-SOURCE73-availability-des11.json').read_text());cid=m['container']
meta=json.loads(subprocess.check_output(D+['inspect',cid]))[0]
assert meta['Config']['Labels']['lajur.operation']==m['operation'] and meta['HostConfig']['NetworkMode']=='none'
o=Q/'INTEGRATION-INSTALL.json';assert not o.exists()
r=dict(status='STARTED_FORMAL_READ_INSTALL',operation=m['operation'],schema='0074',extension='conversion-availability-read-v1',business_writes=0,beta_touched=False)
o.write_text(json.dumps(r,indent=2)+'\n')
child=r'''import json,sys,hashlib,subprocess
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
p=json.load(sys.stdin)
def facts():
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
  tables={}
  for(t,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
   rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(t))).fetchall();tables[t]=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()
  registries=c.execute('SELECT lajur.registri_inti_keuangan74(),lajur.registri_lot_fisik72(),lajur.registri_kesiapan_konversi()').fetchone()
  return tables,registries
before=facts();assert before[1][2]==p['seal']
def run(raw,expected):
 x=subprocess.run(['/usr/lib/postgresql/18/bin/psql','-X','-w','-q','-h','/var/run/postgresql','-U','postgres','-d','postgres'],input=raw,text=True,capture_output=True,timeout=90)
 assert (x.returncode==0)==expected,(x.returncode,x.stderr[-1500:])
 return x.returncode
cases=[]
for i in range(2):
 run(p['sql'],True);assert facts()==before;cases.append('idempotent_install_'+str(i+1))
anchor='SELECT pg_advisory_xact_lock(714602983771::bigint);'
clean=p['sql'].replace(anchor,anchor+'\nDROP FUNCTION lajur.registri_kesiapan_konversi();\nDROP FUNCTION lajur.baca_kesiapan_konversi(text,jsonb);',1).replace('COMMIT;','ROLLBACK;')
run(clean,True);assert facts()==before;cases.append('clean_install_then_rollback_preserves_schema74')
partial=p['sql'].replace(anchor,anchor+'\nDROP FUNCTION lajur.baca_kesiapan_konversi(text,jsonb);',1)
run(partial,False);assert facts()==before;cases.append('partial_footprint_rejected_and_rolled_back')
print(json.dumps(dict(status='PASS_FORMAL_READ_INSTALL_COMPATIBILITY',cases=cases,tables_unchanged=len(before[0]),registries_unchanged=True,canonical_module_count=71,business_writes=0)))
'''
p=subprocess.run(D+['exec','-i','-u','postgres',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(sql=migration(),seal=REGISTRY_SHA)),text=True,capture_output=True,timeout=300)
if p.returncode==0:r.update(json.loads(p.stdout))
else:r.update(status='FAIL_STOP_READBACK',error=p.stderr[-1800:])
o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));raise SystemExit(p.returncode)
