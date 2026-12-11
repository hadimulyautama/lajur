"""Only the missing Sales-only partial-install proof; no repeated composition."""
from pathlib import Path
import sys,json,subprocess,hashlib,io,tarfile
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';sys.path[:0]=[str(W/'rebuild')]
from app import financial_startup74 as gate
m=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74'
o=Q/'INTEGRATED74-SALES-FOOTPRINT.json';assert not o.exists()
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
files={p.name:p.read_bytes()for p in(W/'rebuild/app').glob('*.py')};stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as tf:
 for n,b in files.items():
  e=tarfile.TarInfo('app/'+n);e.size=len(b);e.mode=0o600;e.uid=e.gid=999;tf.addfile(e,io.BytesIO(b))
root='/var/lib/postgresql/footprint74';subprocess.run(d+['exec','-u','postgres',m['container'],'mkdir','-m','700',root],capture_output=True,check=True)
subprocess.run(d+['exec','-i','-u','postgres',m['container'],'tar','-C',root,'-xf','-'],input=stream.getvalue(),capture_output=True,check=True)
child=r'''from pathlib import Path
import sys,json,hashlib
sys.path[:0]=['/tmp/qa-deps','/var/lib/postgresql/footprint74'];import psycopg
from app import financial_startup74 as g,payment_correction_startup73 as prior
p=json.load(sys.stdin);a=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text())
r=dict(status='RUNNING_SALES_ONLY_PARTIAL_DDL_ROLLBACK',full_ci=False,beta_touched=False)
with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',user='lajur_pilot_a',password=a['db_passwords']['lajur_pilot_a'],dbname='postgres',sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem')as c:
 c.execute('SET TRANSACTION READ ONLY');assert not g.present(c)and prior.ready(c);r['genuine_a_clean73_ready']=True
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)as c:
 def fingerprint():return c.execute("SELECT md5(jsonb_agg(to_jsonb(p)ORDER BY p.oid)::text)FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace").fetchone()[0]
 before=fingerprint();assert not g.present(c)
 with c.transaction(force_rollback=True):
  c.execute(p['sales_ddl']);c.execute('SET LOCAL ROLE postgres')
  assert c.execute("SELECT to_regclass('lajur.item_retur_aset74')IS NULL AND to_regclass('lajur.asal_baris_retur74')IS NULL AND to_regprocedure('lajur.registri_inti_keuangan74()')IS NULL").fetchone()==(True,)
  assert g.present(c)and not prior.ready(c);r['sales_only_partial_detected_without_purchase_or_registry']=True
 assert not g.present(c)and fingerprint()==before;r['rollback_exact']=True
r['status']='PASS_GENUINE_CLEAN73_AND_SALES_ONLY_PARTIAL_FOOTPRINT';print(json.dumps(r))
'''
payload=dict(sales_ddl=(W/'backend/migrations/0074_sales_unbilled_return_sources.sql').read_text())
o.write_text(json.dumps(dict(status='INTENT_SALES_ONLY_PARTIAL_FOOTPRINT',operation=m['operation']),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(payload),capture_output=True,text=True,timeout=70)
o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
r=json.loads(x.stdout)if x.returncode==0 else dict(status='FAIL_STOP_SALES_ONLY_FOOTPRINT',error=x.stderr[-1800:]);r.update(operation=m['operation'],footprint_sha256=hashlib.sha256(gate.FOOTPRINT.encode()).hexdigest(),source_files={n:hashlib.sha256(b).hexdigest()for n,b in files.items()});o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k!='source_files'}));raise SystemExit(x.returncode)
