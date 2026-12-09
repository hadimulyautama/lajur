"""Read exact source/target metadata on one owned69 clone, then rollback DDL.

Local-only QA. No financial writes, external transport, production connection,
helper grants, global role changes or schema promotion are implemented here.
"""
from pathlib import Path
import ast,hashlib,io,json,os,subprocess,sys,tarfile,uuid
W=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(W/'rebuild/tools'))
from purchasing70_source import assembled
assert not any(k.startswith('RAILWAY_')for k in os.environ)
CID='bcdc46355ddf8e00217f743693921426985c7c358b04f174887efdb72be5d42b'
DB='lajur_dp70_calibration_readerfix2'
OUT=W/'docs/qa/dp-pembelian86/CALIBRATION70-READERFIX2.json'
assert not OUT.exists(),'Inspect prior calibration receipt before any retry'
source,module,_,_=assembled();dest='/tmp/lajur-native68/dp86/calibration-'+module[1][:12]
files={str(p.relative_to(W/'rebuild')):p.read_bytes()for p in(W/'rebuild/app').glob('*.py')}
files['migration.sql']=source.encode()
tree=ast.parse((W/'rebuild/tools/maintenance_core.py').read_text())
queries=next(ast.literal_eval(n.value)for n in tree.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='QUERIES'for t in n.targets))
tree=ast.parse((W/'rebuild/tools/migrasi_indeks_buku_besar.py').read_text())
base=next(n.value for n in tree.body if isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='BASE_CATALOG'for t in n.targets))
base_sql=eval(compile(ast.Expression(base),'<owned BASE_CATALOG>','eval'),{'__builtins__':{}},{'INDEX':'baris_jurnal_perusahaan_akun_nilai_idx'})
files['metadata-queries.json']=json.dumps(queries).encode();files['base-catalog.sql']=base_sql.encode()
stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w:gz')as archive:
 for name,raw in files.items():
  info=tarfile.TarInfo(name);info.size=len(raw);info.mode=0o644;archive.addfile(info,io.BytesIO(raw))
raw=stream.getvalue()
base=['/usr/local/bin/docker','--context','desktop-linux','exec','-i',CID]
def run(args,body):
 r=subprocess.run(base+args,input=body,capture_output=True,timeout=40)
 if r.returncode:raise RuntimeError(r.stderr.decode()[-2000:])
 return r.stdout
OUT.write_text(json.dumps(dict(status='STARTED',database=DB,module=module,destination=dest,no_financial_writes=True),indent=2)+'\n')
# Fresh clone is cheap and belongs to this calibration only. Existing source,
# runtime-fixture86 and historical QA databases are never overwritten.
cmd="SELECT count(*) FROM pg_database WHERE datname='"+DB+"';"
assert run(['gosu','postgres','psql','-X','-At','-d','postgres'],cmd.encode()).strip()==b'0'
assert run(['gosu','postgres','psql','-X','-At','-d','postgres'],b"SELECT datallowconn::text||'/'||shobj_description(oid,'pg_database')FROM pg_database WHERE datname='lajur_restore_indeks32_e687642052904f0e_source69';").strip()==b'false/lajur-index32-backup:e687642052904f0ebdecc0152975a50a'
run(['gosu','postgres','psql','-X','-v','ON_ERROR_STOP=1','-d','postgres'],('CREATE DATABASE '+DB+' TEMPLATE lajur_restore_indeks32_e687642052904f0e_source69;').encode())
code="import pathlib,sys,tarfile,io,hashlib;d=pathlib.Path("+repr(dest)+");assert not d.exists();raw=sys.stdin.buffer.read();assert hashlib.sha256(raw).hexdigest()=="+repr(hashlib.sha256(raw).hexdigest())+";d.mkdir(mode=0o755);t=tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz');assert all(m.isfile()and'..'not in pathlib.PurePosixPath(m.name).parts and not m.name.startswith('/')for m in t.getmembers());t.extractall(d,filter='data');print('LOCAL_SOURCE_INSTALLED')"
run(['/usr/local/bin/python','-B','-c',code],raw)
child='''import json,sys,hashlib,pathlib
from collections import Counter
sys.path[:0]=['/tmp/qa-deps',DEST]
import psycopg
from app import purchasing_startup69 as before,advances_startup70 as after
queries=json.loads(pathlib.Path(DEST+'/metadata-queries.json').read_text())
base_query=pathlib.Path(DEST+'/base-catalog.sql').read_text()
def canonical(v):return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def sorted_rows(rows):return sorted(rows,key=lambda x:json.dumps(x,sort_keys=True,separators=(',',':')))
def metadata(c):return{k:c.execute(q).fetchall()for k,q in queries.items()}
def mdigest(v):return canonical({k:sorted_rows(v[k])for k in('definitions','acl')})
with psycopg.connect(host='/var/run/postgresql',dbname=DB,user='postgres',autocommit=True)as c:
 assert c.execute('SELECT current_database()').fetchone()==(DB,)
 assert before.ready(c)
 old_checks=list(before.catalogue_checks());old_results=[c.execute(q,p).fetchone()[0]for q,p,e in old_checks]
 assert old_results==[e for q,p,e in old_checks]
 old_meta=metadata(c)
 c.execute('BEGIN')
 try:
  c.execute(pathlib.Path(DEST+'/migration.sql').read_text(),prepare=False)
  c.execute("INSERT INTO lajur.migrasi_modul VALUES('0070_uang_muka_pembelian',%s)",(PIN,))
  c.execute('SET CONSTRAINTS ALL IMMEDIATE')
  new_meta=metadata(c)
  assert set(old_meta)==set(new_meta)
  assert set(k for k in old_meta if old_meta[k]!=new_meta[k])<=set(['definitions','acl'])
  checks=[]
  for q,p,e in old_checks:
   observed=c.execute(q,p).fetchone()[0]
   checks.append(dict(key=hashlib.sha256(q.encode()).hexdigest(),before=e,after=observed,is_registry=q==before.REGISTRY))
  # No body/value pin is inferred from a marker or an environment variable.
  result=dict(status='PASS_DDL_ROLLBACK_CALIBRATED',database=DB,module_sha256=PIN,
   before_metadata=mdigest(old_meta),after_metadata=mdigest(new_meta),checks=checks,
   expected=c.execute(after.CATALOG).fetchone()[0],core_after=c.execute(base_query).fetchone()[0],
   table_count_before=c.execute("SELECT count(*)FROM pg_class a JOIN pg_namespace n ON n.oid=a.relnamespace WHERE n.nspname='lajur'AND a.relkind='r'").fetchone()[0]-3,
   table_count_after=c.execute("SELECT count(*)FROM pg_class a JOIN pg_namespace n ON n.oid=a.relnamespace WHERE n.nspname='lajur'AND a.relkind='r'").fetchone()[0],
   no_financial_writes=True, metadata_delta={k:dict(removed=list((Counter(map(str,old_meta[k]))-Counter(map(str,new_meta[k]))).elements()),added=list((Counter(map(str,new_meta[k]))-Counter(map(str,old_meta[k]))).elements()))for k in ('definitions','acl')})
 finally:c.execute('ROLLBACK')
 assert c.execute("SELECT lajur.registri_penyelesaian69(),to_regclass('lajur.dokumen_uang_muka70')IS NULL").fetchone()==(before.MIGRATION_SHA,True)
 print(json.dumps(result))
'''.replace('DEST',repr(dest)).replace('DB',repr(DB)).replace('PIN',repr(module[1]))
try:
 result=json.loads(run(['gosu','postgres','/usr/local/bin/python','-B','-c',child],b''))
 OUT.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items()if k not in('checks','metadata_delta')},indent=2))
except Exception as e:
 OUT.write_text(json.dumps(dict(status='FAILED_RECONCILE',database=DB,module=module,destination=dest,error=str(e)),indent=2)+'\n');raise
