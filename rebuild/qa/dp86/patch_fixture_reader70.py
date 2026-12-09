"""Exact reader-only fixture delta. Never reruns70 or touches hosted data."""
from pathlib import Path
import hashlib,json,subprocess,sys,time
W=Path(__file__).resolve().parents[3];R=W/'docs/qa/dp-pembelian86';out=R/'READER70-FIXTURE-PATCH.json';assert not out.exists();before=json.loads((R/'RUNTIME70-START4.json').read_text());assert before['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING'
D=['/usr/local/bin/docker','--context','desktop-linux'];cid=before['container'];sys.path.insert(0,str(W/'rebuild/tools'));from aset64_source import definition
sql=(W/'backend/migrations/0070_uang_muka_pembelian_baca.sql').read_text();patch='\n'.join(definition(sql,n).replace('CREATE FUNCTION','CREATE OR REPLACE FUNCTION',1)for n in['_ringkasan_uang70','baca_uang_muka_pembelian70'])
new=json.loads((R/'CALIBRATION70-READERFIX2-SEAL.json').read_text())
state=dict(status='BEFORE_DRAIN_EXACT_OWNED_FIXTURE',container=cid,old_module='06c93a6119977f5e0941f8578bbddd45e3ed5fb6a559c69c6ff986b6911012b2',new_module=new['module'],database=before['database'],supervisor=before['pid'],financial_mutations=False)
out.write_text(json.dumps(state,indent=2)+'\n')
stop='''from pathlib import Path
import os,json,time,signal
p=Path('/proc/380');assert p.exists();assert(p/'cmdline').read_bytes().replace(b'\\0',b' ').strip()==b'/usr/local/bin/python -B /app/start.py'
assert next(x for x in(p/'status').read_text().splitlines()if x.startswith('Uid:')).split()[1:]==['65532']*4
os.kill(380,signal.SIGTERM)
def exited(pid):
 p=Path('/proc')/str(pid)/'status';return not p.exists()or next(x for x in p.read_text().splitlines()if x.startswith('State:')).split()[1]=='Z'
deadline=time.monotonic()+45
while time.monotonic()<deadline and not all(exited(p)for p in[380,381,382]):time.sleep(.1)
assert all(exited(p)for p in[380,381,382]);print(json.dumps(dict(status='PASS_EXACT_OWNED_RUNTIME_STOPPED',pids=[380,381,382])))
'''
x=subprocess.run(D+['exec','-i',cid,'/usr/local/bin/python','-B','-c',stop],capture_output=True,text=True,timeout=50);assert x.returncode==0,x.stderr[-1200:];state['drain']=json.loads(x.stdout);state['status']='DRAINED_BEFORE_READER_PATCH';out.write_text(json.dumps(state,indent=2)+'\n')
child='''import sys,json,time
from pathlib import Path
sys.path[:0]=['/tmp/qa-deps','/var/lib/postgresql/lajur-release-advances70/code']
import maintenance_core as core,advances70_maintenance as op
p=json.load(sys.stdin)
with core.connect(p['database'])as c:
 assert c.execute('SELECT lajur.registri_uang_muka70()').fetchone()==(p['old_module'],)
 assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname=current_database()AND pid<>pg_backend_pid()AND backend_type='client backend'").fetchone()==(0,)
 before=core.read_snapshot(c,time.monotonic()+25);assert op.shared.metadata_digest(before)=='e30233b5e65b667fb43ff0ffaa5a9cfc0350e765a060051d17771ecd05a343d4'
 with c.transaction():
  c.execute(p['sql'],prepare=False)
  assert c.execute("UPDATE lajur.migrasi_modul SET sha256=%s WHERE versi='0070_uang_muka_pembelian'AND sha256=%s",(p['new_module'],p['old_module'])).rowcount==1
  c.execute('SET CONSTRAINTS ALL IMMEDIATE')
  defs={k:c.execute(q).fetchall()for k,q in core.QUERIES.items()};assert op.shared.metadata_digest(defs)==p['target_metadata']
 after=core.read_snapshot(c,time.monotonic()+25)
 assert set(before['tables'])==set(after['tables'])and len(after['tables'])==200
 assert before['sequences']==after['sequences']
 assert all(v==after['tables'][n]for n,v in before['tables'].items()if n!='migrasi_modul')
 assert c.execute('SELECT lajur.registri_uang_muka70()').fetchone()==(p['new_module'],)
 result=dict(status='PASS_TWO_READERS_ONLY_FACTS_UNCHANGED',database=p['database'],module=p['new_module'],metadata=op.shared.metadata_digest(after),tables=200,four_sequences_unchanged=True,all_financial_facts_unchanged=True)
print(json.dumps(result))
'''
payload=state|dict(sql=patch,target_metadata=new['target_metadata'])
x=subprocess.run(D+['exec','-i',cid,'gosu','postgres','/usr/local/bin/python','-B','-c',child],input=json.dumps(payload),capture_output=True,text=True,timeout=40)
state.update(status='PASS_READER_PATCHED_RUNTIME_STOPPED'if x.returncode==0 else'HOLD_READER_PATCH_RECONCILE',result=json.loads(x.stdout)if x.returncode==0 else None,error=x.stderr[-2000:]if x.returncode else None);out.write_text(json.dumps(state,indent=2)+'\n');print(json.dumps(state));raise SystemExit(x.returncode)
