"""Private synthetic backup/restore before two independent race outcomes."""
from pathlib import Path
import json,subprocess,hashlib,tarfile,io,os
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());worker=json.loads((Q/'ASSET74-HISTORICAL-WORKER.json').read_text());assert worker['status']=='PASS_REAL_SYSTEM_OCTOBER_BOTH_NOVEMBER_NORMAL_NO_MANUAL_POSTING';o=Q/'ASSET74-HISTORY-BACKUP-RESTORE.json';assert not o.exists();d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r"""from pathlib import Path
import sys,json,hashlib,subprocess
sys.path[:0]=['/tmp/qa-deps','/var/lib/postgresql/metadata74-final32'];import psycopg
from psycopg import sql
from app import financial_startup74 as gate
p=json.load(sys.stdin);root=Path('/var/lib/postgresql/return74-bootstrap');out=root/'asset65-history-backup-restore.json';assert not out.exists();dump=root/'asset65-before-races.dump';assert not dump.exists();name='lajur_return74_race_workerfirst';a=json.loads((root/'auth.private.json').read_text());r=dict(status='INTENT_SYNTHETIC_BACKUP_RESTORE_RACE_BRANCH',operation=p['operation'],container=p['container'],database=name,full_ci=False,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
def admin(db='postgres'):return psycopg.connect(host='/var/run/postgresql',user='postgres',dbname=db,autocommit=True)
def facts(c):
 result={}
 for name, in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(name))).fetchall();result[name]=dict(count=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
 return dict(tables=result,sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall(),catalogue=c.execute(gate.CATALOG).fetchone()[0])
save()
try:
 with admin()as c:
  assert c.execute('SELECT FROM pg_database WHERE datname=%s',(name,)).fetchone()is None
  assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname=current_database()AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,)
  before=facts(c);assert before['catalogue']==gate.EXPECTED;r['before']=before;save()
 x=subprocess.run(['/usr/lib/postgresql/18/bin/pg_dump','-h','/var/run/postgresql','-U','postgres','-Fc','-d','postgres','-f',str(dump)],capture_output=True,timeout=45);assert x.returncode==0,x.stderr.decode()[-1000:]
 r.update(dump_sha256=hashlib.sha256(dump.read_bytes()).hexdigest(),dump_bytes=dump.stat().st_size,status='BACKUP_VERIFIED_BEFORE_RESTORE');save()
 with admin()as c:c.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
 r['database_created']=True;save();x=subprocess.run(['/usr/lib/postgresql/18/bin/pg_restore','-h','/var/run/postgresql','-U','postgres','--exit-on-error','--single-transaction','-d',name,str(dump)],capture_output=True,timeout=60);assert x.returncode==0,x.stderr.decode()[-1500:]
 with admin(name)as c:after=facts(c);assert before==after
 for role in ['lajur_pilot_a','lajur_pilot_b']:
  with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',user=role,password=a['db_passwords'][role],dbname=name,sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem')as c:
   c.execute('SET TRANSACTION READ ONLY');assert gate.ready(c)and c.execute('SELECT session_user,current_user').fetchone()==(role,role)
 r.update(status='PASS_ALL215_TABLES_SEQUENCES_CATALOGUE_EXACT_AND_ROLES_READY_AFTER_RESTORE',table_count=len(after['tables']),role_tls_ready=True,connections_closed=True);save();print(json.dumps({k:v for k,v in r.items()if k!='before'}))
except BaseException as e:r.update(status='STOP_RECONCILE_SYNTHETIC_BACKUP_RESTORE',error_type=type(e).__name__,error=str(e));save();raise
"""
o.write_text(json.dumps(dict(status='INTENT_BACKUP_RESTORE_SYNTHETIC',operation=m['operation']),indent=2)+'\n');x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(operation=m['operation'],container=m['container'])),text=True,capture_output=True,timeout=140);o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr);z=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/asset65-history-backup-restore.json'],text=True,capture_output=True,timeout=10);r=json.loads(z.stdout)if z.returncode==0 else dict(status='STOP_READBACK_REQUIRED',error=x.stderr[-1500:]);o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k!='before'}));raise SystemExit(x.returncode)
