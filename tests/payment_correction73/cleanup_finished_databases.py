"""Remove five completed disposable phase DBs by exact manifest, never live v4.
No FORCE, backend termination, shared source or container deletion is used.
"""
import json,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];F=ROOT/'docs/qa/payment_correction73';D=['/usr/local/bin/docker','--context','desktop-linux'];out=F/'FINISHED-DATABASE-CLEANUP.json';assert not out.exists()
current=json.loads((F/'FIXTURE-CURRENT.json').read_text());cid=current['container'];assert current['generation']==4
specs=[]
for manifest,proof in [('FIXTURE.json','PROTOTYPE-LIFECYCLE.json'),('FIXTURE-v2.json','PROTOTYPE-v2-COMPLETE-LIFECYCLE.json'),('FIXTURE-v3.json','BANK-NEGATIVE-SEALED73.json')]:
 m=json.loads((F/manifest).read_text());p=json.loads((F/proof).read_text());assert p['status'].startswith('PASS')and m['container']==cid
 specs.append(dict(database=m['database'],manifest=manifest,proof=proof,proof_status=p['status']))
for version,proof in[(3,'SEALED-INSTALL-v3.json'),(4,'ACCOUNT-PERIOD-GUARDS-v4.json')]:
 m=json.loads((F/('SEALED-INSTALL-v'+str(version)+'.json')).read_text());p=json.loads((F/proof).read_text());assert m['status']=='PASS_SEALED73_BACKUP_RESTORE_INSTALL'and p['status'].startswith('PASS')
 specs.append(dict(database=m['restore_database'],manifest='SEALED-INSTALL-v'+str(version)+'.json',proof=proof,proof_status=p['status']))
assert len(specs)==len({x['database']for x in specs})==5
r=dict(status='INTENT_REMOVE_FINISHED_DATABASES',container=cid,current_protected=current['database'],results=[],beta_touched=False,evidence_retained=True)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
def sql(q):
 x=subprocess.run(D+['exec','-i','-u','postgres',cid,'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d','postgres'],input=q,text=True,capture_output=True,timeout=20)
 if x.returncode:raise RuntimeError(x.stderr[-1000:])
 return x.stdout.strip()
def literal(s):assert "'"not in s;return "'"+s+"'"
def count():return int(sql('SELECT count(*)FROM pg_database'))
r['database_count_before']=count();save()
try:
 for entry in specs:
  db=entry['database'];assert db.startswith('uji_lajur_payment73_')and db!=current['database']and not any(c in db for c in "'\";")
  observed=json.loads(sql("SELECT jsonb_build_object('exists',EXISTS(SELECT FROM pg_database WHERE datname="+literal(db)+"),'clients',(SELECT count(*)FROM pg_stat_activity WHERE datname="+literal(db)+"))"));assert observed==dict(exists=True,clients=0)
  x=dict(entry,status='INTENT_DROP_FINISHED_ONLY',clients=0);r['results'].append(x);save();sql('DROP DATABASE "'+db+'";');assert sql('SELECT count(*)FROM pg_database WHERE datname='+literal(db))=='0';x['status']='PASS_FINISHED_DATABASE_REMOVED';save()
 r.update(status='PASS_FIVE_FINISHED_DATABASES_REMOVED',count=5,database_count_after=count());assert r['database_count_after']==r['database_count_before']-5;save();print(json.dumps({k:v for k,v in r.items()if k!='results'}))
except BaseException as e:r.update(status='STOP_RECONCILE_FINISHED_DATABASE_CLEANUP',error=str(e));save();raise
