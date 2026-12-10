"""Create/reconcile a disposable synthetic71 clone; never a hosted target.
The content-addressed database identity prevents replaying an uncertain seed.
No real transaction or private helper privilege is changed.
"""
from pathlib import Path
import subprocess,json,sys,hashlib
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'rebuild/tools'),str(ROOT/'rebuild')]
from purchasing71_source import assembled,PRIOR_SHA
from migrasi_penanggung_biaya_dimuka import literal
CONTAINER='186805c9d82a'
DOCKER=['/usr/local/bin/docker','--context','desktop-linux']
def call(db,sql):
 return subprocess.run(DOCKER+['exec','-i','-u','postgres',CONTAINER,'psql','-X','-v','ON_ERROR_STOP=1','-At','-d',db],input=sql,text=True,capture_output=True,timeout=45)
def main():
 raw,module,_,before=assembled();database='lajur_supplier71_'+module[1][:16]
 mode=subprocess.run(DOCKER+['inspect','--format','{{.HostConfig.NetworkMode}}',CONTAINER],capture_output=True,text=True,check=True).stdout.strip()
 assert mode=='none','Only the approved isolated fixture container is eligible'
 proof=call('postgres',"SELECT lajur.registri_uang_muka70(),(SELECT count(*)FROM pg_tables WHERE schemaname='lajur');")
 assert proof.returncode==0 and proof.stdout.strip()==PRIOR_SHA+'|200',proof.stderr
 intent=dict(status='INTENT_SYNTHETIC_ONLY',container=CONTAINER,database=database,module=module,source=PRIOR_SHA,network=mode,source_unchanged=True)
 out=ROOT/'docs/qa/paket-pemasok-lot71/NATIVE-FIXTURE-SETUP.json'
 if out.exists():
  previous=out.read_bytes();archive=out.with_name('NATIVE-FIXTURE-SETUP-HISTORY-'+hashlib.sha256(previous).hexdigest()[:16]+'.json')
  if not archive.exists():archive.write_bytes(previous)
 out.write_text(json.dumps(intent,indent=2)+'\n')
 exists=call('template1','SELECT datname FROM pg_database WHERE datname='+literal(database)+';')
 assert exists.returncode==0,exists.stderr
 if not exists.stdout.strip():
  created=call('template1','CREATE DATABASE "'+database+'" TEMPLATE postgres;')
  if created.returncode:raise RuntimeError('Clone result requires reconciliation: '+created.stderr[-2000:])
 current=call(database,"SELECT to_regprocedure('lajur.registri_uang_pemasok71()')IS NOT NULL;")
 assert current.returncode==0,current.stderr
 if current.stdout.strip()=='f':
  # Existing public façades keep genuine-human context. The explicit four-RPC
  # grant is part of the candidate source; no private helper/table is granted.
  sql='BEGIN;\n'+raw+'\nINSERT INTO lajur.migrasi_modul VALUES('+literal(module[0])+','+literal(module[1])+');\nCOMMIT;\n'
  installed=call(database,sql)
  if installed.returncode:
   intent.update(status='FAIL_INSTALL_ROLLED_BACK',stderr_tail=installed.stderr[-4000:]);out.write_text(json.dumps(intent,indent=2)+'\n');print(json.dumps(intent));return 1
 verified=call(database,"SELECT lajur.registri_uang_pemasok71(),(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),(SELECT count(*)FROM lajur.jurnal),has_function_privilege('lajur_pilot_a','lajur._apply_supplier_money71(uuid,uuid,jsonb)','EXECUTE'),has_function_privilege('lajur_pilot_a','lajur.simpan_uang_pemasok71(jsonb)','EXECUTE');")
 good=verified.returncode==0 and verified.stdout.startswith(module[1]+'|205|')and verified.stdout.strip().endswith('|f|t')
 intent.update(status='PASS_SYNTHETIC_SETUP_ONLY'if good else'FAIL_VERIFY',observed=verified.stdout.strip(),stderr_tail=verified.stderr[-3000:],financial_posting_tested=False)
 out.write_text(json.dumps(intent,indent=2)+'\n');print(json.dumps(intent));return 0 if good else 1
if __name__=='__main__':sys.exit(main())
