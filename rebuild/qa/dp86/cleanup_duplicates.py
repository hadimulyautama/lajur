"""Remove only verified generated duplicates; retain all unique QA and archives."""
from pathlib import Path
import json,subprocess
OUT=Path(__file__).resolve().parents[3]/'docs/qa/dp-pembelian86/LAB-DUPLICATE-CLEANUP-RECONCILED.json'
assert not OUT.exists(),'Inspect receipt before retry'
child='''from pathlib import Path
import hashlib,json,sys,time,os
sys.path[:0]=['/tmp/qa-deps','/var/lib/postgresql/lajur-release-purchasing69/code']
import psycopg
from psycopg import sql
import maintenance_core as core
assert os.getuid()==999 and not any(k.startswith('RAILWAY_')for k in os.environ)
root=Path('/var/lib/postgresql/lajur-dp86-cleanup-20261209');assert not root.exists();root.mkdir(mode=0o700)
receipt=root/'receipt.json';state=dict(status='STARTED',deleted=[],archives_preserved=[],estimated_bytes_released=0)
def save():receipt.write_text(json.dumps(state,indent=2)+'\\n');receipt.chmod(0o600)
save()
release=Path('/var/lib/postgresql/lajur-release-purchasing69/runs/2987fb5724494d98a042c4c68b7527d3');checks=[]
for directory in[release,release/'target69-restore']:
 proof=json.loads((directory/'backup-summary.json').read_text());quarantine=json.loads((directory/'restore-quarantine.json').read_text())
 assert proof['status']=='PASS_INTERNAL_BACKUP_RESTORE'and proof['sequences']==4 and proof['restore_quarantined']is True
 assert quarantine['status']=='RESTORE_QUARANTINED'and quarantine['operation']=='2987fb5724494d98a042c4c68b7527d3'
 actual=hashlib.sha256((directory/'source-frozen.dump').read_bytes()).hexdigest();assert actual==proof['sha256']
 checks.append(dict(name=proof['restore_database'],oid=quarantine['oid'],quarantined=True));state['archives_preserved'].append(dict(path=str(directory/'source-frozen.dump'),sha256=actual,tables=proof['tables'],sequences=4))
with psycopg.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=True)as c:source=core.read_snapshot(c,time.monotonic()+40)
with psycopg.connect(host='/var/run/postgresql',dbname='lajur_dp70_calibration_01b3880',user='postgres',autocommit=True)as c:
 assert c.execute("SELECT lajur.registri_penyelesaian69(),to_regclass('lajur.dokumen_uang_muka70')IS NULL").fetchone()==('de71c6008c7a9871942a7b24d936aae60c2bdc2a12b24a891c828e8b2a8f59aa',True)
 clone=core.read_snapshot(c,time.monotonic()+40)
assert source==clone,'Keep calibration clone: snapshot differs'
state['calibration_clone_full_snapshot_identical']=True;checks.append(dict(name='lajur_dp70_calibration_01b3880',quarantined=False));save()
with psycopg.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',autocommit=True)as c:
 for target in checks:
  name=target['name'];assert name in['lajur_restore_indeks32_2987fb5724494d98_source68','lajur_restore_indeks32_2987fb5724494d98_target69','lajur_dp70_calibration_01b3880']
  row=c.execute("SELECT d.oid,d.datallowconn,r.rolname,pg_database_size(d.oid),(SELECT count(*)FROM pg_stat_activity WHERE datid=d.oid)FROM pg_database d JOIN pg_roles r ON r.oid=d.datdba WHERE datname=%s",(name,)).fetchone();assert row and row[2]=='postgres'and row[4]==0
  if target['quarantined']:assert row[0]==target['oid']and row[1]is False
  assert c.execute('SELECT count(*)FROM pg_prepared_xacts WHERE database=%s',(name,)).fetchone()==(0,)
  state['current']=dict(name=name,oid=row[0]);save();c.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(name)))
  state['deleted'].append(dict(name=name,oid=row[0],estimated_bytes=row[3]));state['estimated_bytes_released']+=row[3];state['current']=None;save()
state['status']='PASS_ONLY_DUPLICATES_REMOVED_ARCHIVES_PRESERVED';save();print(json.dumps(state))
'''
OUT.write_text(json.dumps(dict(status='STARTED',reconciles='LAB-DUPLICATE-CLEANUP.json',reason='Previous attempt failed before deletion when writing a receipt to root-owned test directory; use postgres-owned private receipt directory.'))+'\n')
r=subprocess.run(['/usr/local/bin/docker','--context','desktop-linux','exec','-i','bcdc46355ddf8e00217f743693921426985c7c358b04f174887efdb72be5d42b','gosu','postgres','/usr/local/bin/python','-B','-c',child],capture_output=True,text=True,timeout=55)
d=json.loads(r.stdout)if r.returncode==0 else dict(status='FAILED_RECONCILE_BEFORE_RETRY',error=r.stderr[-2000:]);OUT.write_text(json.dumps(d,indent=2)+'\n');print(json.dumps(d,indent=2));raise SystemExit(r.returncode)
