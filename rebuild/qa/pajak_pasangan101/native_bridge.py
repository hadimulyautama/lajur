"""One scoped native calibration of the final PPN bridge. Not a release seal.
Runs only in the official Actions owned PG18.7 service; no hosted database.
Existing closing/positive-due suites are reused and never invoked here.
"""
from __future__ import annotations
import ast,hashlib,importlib.util,json,os,re,secrets,shutil,subprocess,sys,tempfile,time,traceback
from datetime import date
from pathlib import Path
from uuid import uuid4
import psycopg
ROOT=Path(__file__).resolve().parents[3]
BASE='7c6724f9d69ab37637db5e92a1d8c8fa7583ba48'
FOUNDATION='07600ba7bf51844e28fda54996436843305de028'
PROOF='224224736f42fa77d57d51c61f6622e4428017e0'
sys.path[:0]=[str(ROOT/'rebuild'),str(ROOT/'rebuild/tools'),str(ROOT/'rebuild/qa/worker100'),str(Path(__file__).parent)]
import pajak_pasangan75_source as b
from app import financial_startup74 as prior,pajak_pasangan_startup as extension,pajak_pasangan as pair
report={'scope':'native bridge calibration, not a hosted seal','status':'RUNNING','checks':[],'full_ci':False,'beta_writes':False}
q=None
def check(name,ok,**data):
 assert ok,name
 report['checks'].append(dict(name=name,status='PASS',**data));print('PASS '+name,flush=True)
def run(args,timeout=60):
 p=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if p.returncode:raise RuntimeError('Scoped command failed: '+args[0]+': '+p.stderr[-800:])
 return p.stdout
def scope():
 assert os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('RUNNER_ENVIRONMENT')=='github-hosted'
 assert os.environ.get('GITHUB_REPOSITORY')=='hadimulyautama/lajur'and os.environ.get('GITHUB_EVENT_NAME')=='pull_request'
 assert os.environ.get('PPN_NATIVE_SCOPE')=='OWNED_SYNTHETIC_BRIDGE_ONLY'
 assert not any(k.startswith(('RAILWAY_','LAJUR_','PG'))for k in os.environ)
 pr=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())['pull_request']
 assert pr['base']['sha']==BASE and pr['head']['repo']['private']and pr['head']['repo']['full_name']=='hadimulyautama/lajur'
 assert run(['git','rev-parse','HEAD']).strip()==pr['head']['sha']
 cid=os.environ['FIXTURE_CONTAINER'];assert re.fullmatch('[0-9a-f]{64}',cid)
 info=json.loads(run(['docker','inspect',cid]))[0]
 assert info['Config']['Image']=='postgres:18.7-bookworm@sha256:1cb81a9168d2cbd336f29a4a363d121929e32d5d448dd5cab596bf6253372e86'
 assert info['HostConfig']['NanoCpus']==500000000 and info['HostConfig']['Memory']==500000000
 assert any(m['Source']=='/tmp/lajur-period101-socket'and m['Destination']=='/var/run/postgresql'for m in info['Mounts'])
 out=Path(os.environ['PPN_NATIVE_OUT']).resolve()
 assert out.parent==Path(os.environ['RUNNER_TEMP']).resolve()and out.name=='ppn-bridge-public'and not out.exists()
 for folder,sha in [('qa-foundation',FOUNDATION),('qa-proofs',PROOF)]:
  assert run(['git','-C',str(ROOT/folder),'rev-parse','HEAD']).strip()==sha
 return cid,out,info['Name']
def load_helper():
 path=ROOT/'qa-foundation/rebuild/qa/period101/period_automation.py'
 spec=importlib.util.spec_from_file_location('ppn_period_foundation',path)
 module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 module.ROOT=ROOT/'rebuild'
 return module
def tls(cid,private):
 # Reuse only the exact reviewed TLS function, without its old runner/imports.
 path=ROOT/'qa-proofs/rebuild/qa/closing_preview101/native.py'
 frozen=run(['git','-C',str(ROOT/'qa-proofs'),'show',PROOF+':rebuild/qa/closing_preview101/native.py'])
 assert path.read_text()==frozen
 tree=ast.parse(frozen);fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef)and n.name=='fixture_tls')
 ns=dict(q=q,psycopg=psycopg,time=time,os=os,report=report)
 exec(compile(ast.Module(body=[fn],type_ignores=[]),'<reviewed fixture_tls>','exec'),ns)
 return ns['fixture_tls'](cid,private)
def canonical_digest():
 return q.fingerprint()
def read_checks(c):
 return {hashlib.sha256(query.encode()).hexdigest():dict(expected=expected,actual=c.execute(query,params).fetchone()[0])for query,params,expected in prior.catalogue_checks()}
def rollback_transaction(c,operation,verify):
 try:
  with c.transaction():
   c.execute('SET LOCAL ROLE lajur_pilot_owner');operation(c);verify(c)
   raise RollbackOnly()
 except RollbackOnly:pass
class RollbackOnly(Exception):pass
def main():
 global q
 cid,out,container_name=scope();out.mkdir()
 private=Path(tempfile.mkdtemp(prefix='ppn-bridge-',dir=os.environ['RUNNER_TEMP']))
 try:
  q=load_helper();q.passwords['postgres']=os.environ['FIXTURE_ADMIN_PASSWORD'];q.ca=tls(cid,private);q.install()
  report['head']=run(['git','rev-parse','HEAD']).strip()
  with q.connect()as c:before=read_checks(c)
  check('exact predecessor all canonical checks',all(v['actual']==v['expected']for v in before.values()),count=len(before))
  baseline=canonical_digest()
  plan=b.compose_bridge(b.VERSION,b.authorized_map());b.verify(plan)
  report['source']={k:getattr(plan,k)for k in ['version','contract_sha256','rendered_sha256','convention','registry_body_md5']}
  with q.connect()as c:
   with c.transaction():
    c.execute(plan.rendered_sql)
    c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',(plan.version,plan.contract_sha256))
  check('additive metadata and bridge do not change canonical facts',canonical_digest()==baseline)
  with q.connect()as c:
   after=read_checks(c)
   catalogue=c.execute(extension.CATALOG).fetchone()[0]
  changed={key:dict(before=before[key]['actual'],after=value['actual'])for key,value in after.items()if value['actual']!=before[key]['actual']}
  report['calibration']={'changed_checks':changed,'checks':after,'pair_catalogue':catalogue,'system_query_sha256':extension.SYSTEM_QUERY_SHA,'system_after':after[extension.SYSTEM_QUERY_SHA]['actual']}
  check('only reviewed PPN-dependent catalogue queries change',set(changed)==set(extension.BEFORE),count=len(changed))
  check('unchanged pair payload has exact independently pinned catalogue',catalogue==extension.EXPECTED)
  for role in ['lajur_pilot_identity','lajur_pilot_a','lajur_pilot_b',*(x['role']for x in q.systems.values())]:
   with q.connect(role)as c:
    check('closed bridge recognizes complete successor '+role,c.execute(prior.REGISTRY).fetchone()==(b.base.BASE74,))
  with q.connect()as c:
   def rejected(c):check('missing successor marker rejected',c.execute(prior.REGISTRY).fetchone()==(None,))
   rollback_transaction(c,lambda c:c.execute('DELETE FROM lajur.migrasi_modul WHERE versi=%s',(plan.version,)),rejected)
   rollback_transaction(c,lambda c:c.execute("UPDATE lajur.migrasi_modul SET sha256=repeat('0',64)WHERE versi=%s",(plan.version,)),lambda c:check('wrong successor source seal rejected',c.execute(prior.REGISTRY).fetchone()==(None,)))
   rollback_transaction(c,lambda c:c.execute("INSERT INTO lajur.migrasi_modul VALUES('foreign_fixture',repeat('f',64))"),lambda c:check('foreign marker rejected',c.execute(prior.REGISTRY).fetchone()==(None,)))
   rollback_transaction(c,lambda c:c.execute('ALTER TABLE lajur.pajak_pasangan DISABLE ROW LEVEL SECURITY'),lambda c:check('pair RLS drift rejected',c.execute(prior.REGISTRY).fetchone()==(None,)))
  for role in ['lajur_pilot_a','lajur_pilot_b']:
   with q.connect(role)as c:
    c.execute("SELECT lajur.buat_rekening('1291','PPN Masukan sintetis','aset','debit','1000')")
    c.execute("SELECT lajur.buat_rekening('2291','PPN Keluaran sintetis','liabilitas','kredit','2000')")
  ids=[uuid4()for _ in range(6)]
  with q.connect('lajur_pilot_a')as c:
   params=(*ids,0,'PPN-SYNTHETIC','PPN sintetis',date(2026,1,1),None,12,'1291','2291','https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021','Synthetic QA scope',False)
   saved=pair.save(c,params);replay=pair.save(c,params)
   check('paired canonical versions atomic and replay once',saved['replayed']is False and replay['replayed']is True and c.execute('SELECT count(*)FROM lajur.versi_pajak_pasangan').fetchone()==(1,)and c.execute('SELECT count(*)FROM lajur.versi_pajak').fetchone()==(2,))
   check('purchase and sale mapping are explicit and separate',c.execute('SELECT arah,akun FROM lajur.versi_pajak ORDER BY arah').fetchall()==[('beli','1291'),('jual','2291')])
  with q.connect('lajur_pilot_b')as c:
   check('tenantB cannot see pair or versions',c.execute('SELECT count(*)FROM lajur.pajak_pasangan').fetchone()==(0,)and c.execute('SELECT count(*)FROM lajur.versi_pajak').fetchone()==(0,))
  for role in ['lajur_pilot_identity',*(v['role']for v in q.systems.values())]:
   with q.connect(role)as c:check('identity/System has no pair write privilege '+role,c.execute('SELECT has_function_privilege(current_user,%s,\'EXECUTE\')',(pair.SIGNATURE,)).fetchone()==(False,))
  check('paired setup never posts or rewrites a journal',canonical_digest()==baseline)
  with q.connect()as c:
   post=read_checks(c);check('catalogue fingerprints stable after actual paired configuration',post==after)
  report['status']='VERIFIED_NATIVE_BRIDGE_CALIBRATION_NOT_FINAL_SEAL'
 except BaseException as e:
  report.update(status='FAILED',error_type=type(e).__name__,error=str(e)[:600]);traceback.print_exc();raise
 finally:
  info=json.loads(run(['docker','inspect',cid]))[0]
  assert info['Name']==container_name and info['Config']['Image'].startswith('postgres:18.7-bookworm@sha256:')
  run(['docker','rm','-f','-v',cid])
  if private.exists():shutil.rmtree(private)
  report['cleanup']={'owned_service_removed':not run(['docker','ps','-aq','--filter','id='+cid]).strip(),'private_tls_removed':not private.exists(),'no_beta_connection':True}
  (out/'native-bridge.json').write_text(json.dumps(report,indent=2,default=str)+'\n')
if __name__=='__main__':main()
