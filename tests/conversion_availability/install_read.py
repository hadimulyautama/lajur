"""Reproducible draft install, NEW owned fixture only; never production/Beta.
Run after prepare_availability_fixture + formal fixture schema74 installer.
Existing installation is a readback case, never automatically replaced.
"""
from pathlib import Path
import json,subprocess,hashlib
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/conversion-availability';D=['/usr/local/bin/docker','--context','desktop-linux'];m=json.loads((W/'docs/qa/direct_return74/FIXTURE74-SOURCE73-availability-des11.json').read_text());o=Q/'READ-INSTALL-REPRO.json';assert not o.exists();cid=m['container'];meta=json.loads(subprocess.check_output(D+['inspect',cid]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
sql=(W/'backend/migrations/pending_conversion_availability.sql').read_text();o.write_text(json.dumps(dict(status='INTENT_INSTALL_NEW_FIXTURE_ONLY',sql_sha256=hashlib.sha256(sql.encode()).hexdigest(),operation=m['operation']))+'\n')
child=r'''import sys,json,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
p=json.load(sys.stdin)
def facts(c):
 out={}
 for(t,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(t))).fetchall();out[t]=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()
 return out
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 assert c.execute("SELECT to_regprocedure('lajur.baca_kesiapan_konversi(text,jsonb)')IS NULL").fetchone()==(True,)
 before=facts(c);old=c.execute('SELECT lajur.registri_lot_fisik72(),lajur.registri_inti_keuangan74()').fetchone();assert old==('12cb15cffbc9618109742d7a35491b84011f7e48bbb08a735bb84839a73aa0fc','71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206')
 c.execute(p['sql']);c.execute('RESET ROLE');assert facts(c)==before
 assert c.execute('SELECT lajur.registri_lot_fisik72(),lajur.registri_inti_keuangan74()').fetchone()==old
 seal=c.execute('SELECT lajur.registri_kesiapan_konversi()').fetchone()[0]
print(json.dumps(dict(status='PASS_NEW_FIXTURE_DRAFT_INSTALL',tables_unchanged=len(before),canonical_registries_unchanged=True,registry=seal,business_writes=0)))
'''
p=subprocess.run(D+['exec','-i','-u','postgres',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(sql=sql)),text=True,capture_output=True,timeout=70);v=json.loads(p.stdout)if p.returncode==0 else dict(status='STOP_READBACK',error=p.stderr[-1400:]);v['operation']=m['operation'];o.write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(v));raise SystemExit(p.returncode)
