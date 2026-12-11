"""One atomic routine migration on existing dummy Lajur Beta; no data reset.
Uses the already-tested payload and official Railway SSH with exact target.
"""
from pathlib import Path
from uuid import UUID
import argparse,gzip,hashlib,json,os,re,shlex,subprocess
from financial74_bundle import beta_migration
PROJECT='5518c07b-e1c9-4876-ae5c-89ac304ca476'
ENVIRONMENT='d88245f4-e0cc-4040-83ea-4ea6406ff50b'
SERVICE='83038144-9a2f-47f7-9644-7346cea62ea6'
ROOT=Path(__file__).resolve().parents[2]

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--sql',action='store_true');p.add_argument('--apply',type=UUID);p.add_argument('--commit');p.add_argument('--receipt');args=p.parse_args()
 sql=beta_migration().encode();sha=hashlib.sha256(sql).hexdigest()
 if args.sql:
  assert args.apply is None;print(sql.decode(),end='');return
 assert args.apply and re.fullmatch('[0-9a-f]{40}',args.commit or'')and args.receipt
 out=Path(args.receipt).resolve();expected=(ROOT/'docs/qa/direct_return74').resolve();assert out.parent==expected and out.suffix=='.json'and not out.exists(),'Read previous operation; never reapply unknown SQL'
 target=dict(RAILWAY_PROJECT_ID=PROJECT,RAILWAY_ENVIRONMENT_ID=ENVIRONMENT,RAILWAY_SERVICE_ID=SERVICE,RAILWAY_DEPLOYMENT_ID=str(args.apply),RAILWAY_GIT_COMMIT_SHA=args.commit,RAILWAY_VOLUME_NAME='lajur-postgres-beta-volume',RAILWAY_VOLUME_MOUNT_PATH='/var/lib/postgresql')
 compressed=gzip.compress(sql,mtime=0)
 remote="import os,sys,json,gzip,hashlib,subprocess;target="+repr(target)+";assert all(os.environ.get(k)==v for k,v in target.items());assert os.path.ismount('/var/lib/postgresql');raw=gzip.decompress(sys.stdin.buffer.read());assert hashlib.sha256(raw).hexdigest()=="+repr(sha)+";p=subprocess.run(['gosu','postgres','env','-i','/usr/lib/postgresql/18/bin/psql','-X','-w','-q','-v','ON_ERROR_STOP=1','-h','/var/run/postgresql','-U','postgres','-d','postgres'],input=raw,stdout=subprocess.PIPE,stderr=subprocess.PIPE);sys.stdout.buffer.write(p.stdout);sys.stderr.buffer.write(p.stderr);sys.exit(p.returncode)"
 command='sh -ec '+shlex.quote('/usr/local/bin/python -B -c '+shlex.quote(remote))
 r=dict(status='INTENT_ONE_ATOMIC_DUMMY_BETA74_MIGRATION',sql_sha256=sha,target=target,reset_performed=False,historical_rehearsal_required=False,full_ci=False);out.write_text(json.dumps(r,indent=2)+'\n')
 env=dict(os.environ,RAILWAY_CALLER='skill:use-railway@1.3.5',RAILWAY_AGENT_SESSION='lajur-release74-20261211')
 try:x=subprocess.run(['railway','ssh','--project',PROJECT,'--environment',ENVIRONMENT,'--service',SERVICE,command],input=compressed,env=env,capture_output=True,timeout=90)
 except BaseException as error:r.update(status='UNKNOWN_MIGRATION_OUTCOME_READBACK_NO_RETRY',error_type=type(error).__name__);out.write_text(json.dumps(r,indent=2)+'\n');raise
 out.with_suffix('.stdout.log').write_bytes(x.stdout);out.with_suffix('.stderr.log').write_bytes(x.stderr)
 r.update(status='COMMIT_ACK_SQL74_REQUIRES_RUNTIME_READBACK'if x.returncode==0 else'STOP_RECONCILE_SQL74_NO_AUTOMATIC_RETRY',exit=x.returncode,stdout_sha256=hashlib.sha256(x.stdout).hexdigest(),stderr_sha256=hashlib.sha256(x.stderr).hexdigest());out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));raise SystemExit(x.returncode)
if __name__=='__main__':main()
