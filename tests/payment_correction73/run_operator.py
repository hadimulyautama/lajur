"""One sealed isolated rehearsal, with durable intent and capacity evidence.
Never retries an uncertain operator, writes Beta, or starts full CI.
"""
from pathlib import Path
import json,subprocess,os,hashlib
ROOT=Path(__file__).resolve().parents[2];F=ROOT/'docs/qa/payment_correction73';stage=json.loads((F/'OPERATOR73-STAGED.json').read_text());assert stage['status']=='PASS_PRIVATE_STAGE_ONLY_NO_OPERATION'
out=F/'OPERATOR73-RUN.json';log=F/'OPERATOR73-stdout.private';err=F/'OPERATOR73-stderr.private';assert not out.exists()and not log.exists()and not err.exists()
r=dict(status='INTENT_ONE_SEALED_SYNTHETIC_OPERATOR',operation=stage['operation'],container=stage['container'],module=stage['module'],config_sha256=stage['config_sha256'],full_ci=False,beta_changes=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save();code='''import sys,threading,time,json
from pathlib import Path
sys.path.insert(0,'/var/lib/postgresql/lajur-release-payment73/code')
import payment_correction73_maintenance as op
sys.argv=['payment_correction73_maintenance.py',*sys.argv[1:]]
mem=Path('/sys/fs/cgroup');before={k:(mem/k).read_text().strip()for k in('memory.max','memory.events','cpu.max')};samples=[];stop=threading.Event();started=time.monotonic()
def monitor():
 while not stop.is_set():samples.append(int((mem/'memory.current').read_text()));stop.wait(.02)
t=threading.Thread(target=monitor,daemon=True);t.start()
try:op.main()
finally:
 stop.set();t.join(timeout=1);after={k:(mem/k).read_text().strip()for k in('memory.max','memory.events','cpu.max')}
 p=op.CODE.parent/'capacity73.json';assert not p.exists();p.write_text(json.dumps(dict(before=before,after=after,sampled_peak_bytes=max(samples),samples=len(samples),interval_ms=20,elapsed_seconds=time.monotonic()-started,scope='Entire owned operator container including tmpfs/PG/source/target restore; sampled max is not kernel peak'),indent=2));p.chmod(0o600)
'''
args=['/usr/local/bin/docker','--context','desktop-linux','exec','-e','LAJUR_PAYMENT73_OPERATOR_FIXTURE=SYNTHETIC_CORE_ONLY','-e','PYTHONPATH=/tmp/qa-deps','-e','PYTHONDONTWRITEBYTECODE=1',stage['container'],'gosu','postgres','/usr/local/bin/python','-B','-c',code,'/var/lib/postgresql/lajur-release-payment73/code/config.json',stage['config_sha256']]
with log.open('xb')as stdout,err.open('xb')as stderr:
 os.chmod(log,0o600);os.chmod(err,0o600);p=subprocess.Popen(args,stdout=stdout,stderr=stderr);r.update(status='OPERATOR_PROCESS_RUNNING',pid=p.pid);save()
 try:rc=p.wait(timeout=110)
 except subprocess.TimeoutExpired:r.update(status='UNKNOWN_OPERATOR_STATUS_NO_RETRY');save();raise
r.update(status='PASS_FORMAL_OPERATOR_SOURCE_TARGET_RESTORE'if rc==0 else'FAIL_OPERATOR_RECONCILE_NO_RETRY',exit_code=rc,stderr_bytes=err.stat().st_size,stdout_sha256=hashlib.sha256(log.read_bytes()).hexdigest(),stderr_sha256=hashlib.sha256(err.read_bytes()).hexdigest())
if rc==0:r['result']=json.loads(log.read_text().splitlines()[-1])
save();print(json.dumps(r));raise SystemExit(rc)
