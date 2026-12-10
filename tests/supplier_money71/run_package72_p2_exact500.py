from pathlib import Path
import json,subprocess,os
q=Path(__file__).resolve().parents[2]/'docs/qa/paket-pemasok-lot71';p=json.loads((q/'PACKAGE72-P2-EXACT500-STAGED-7c4f1d842da1.json').read_text());assert p['status']=='PASS_PRIVATE_STAGE_ONLY_NO_OPERATION'
out=q/'PACKAGE72-P2-EXACT500-RUN-7c4f1d842da1.json';assert not out.exists();r=dict(status='BEFORE_ONE_SEALED_SYNTHETIC_OPERATOR',operation=p['operation'],container=p['scope_capacity']['container'],source_module=p['module'],config_sha=p['config_sha256'],full_ci=False);out.write_text(json.dumps(r,indent=2))
args=['/usr/local/bin/docker','--context','desktop-linux','exec','-e','LAJUR_PACKAGE72_OPERATOR_FIXTURE=SYNTHETIC_CORE_ONLY','-e','PYTHONPATH=/tmp/qa-deps',p['scope_capacity']['container'],'gosu','postgres','python','-B','-c',"import sys,threading,time,json\nfrom pathlib import Path\nsys.path.insert(0,'/var/lib/postgresql/lajur-release-package72/code')\nimport package72_maintenance as op\nsys.argv=['package72_maintenance.py',*sys.argv[1:]]\nmem=Path('/sys/fs/cgroup');before={k:(mem/k).read_text().strip()for k in('memory.max','memory.events','cpu.max')};samples=[];stop=threading.Event();started=time.monotonic()\ndef monitor():\n while not stop.is_set():samples.append(int((mem/'memory.current').read_text()));stop.wait(.02)\nt=threading.Thread(target=monitor,daemon=True);t.start()\ntry:op.main()\nfinally:\n stop.set();t.join(timeout=1);after={k:(mem/k).read_text().strip()for k in('memory.max','memory.events','cpu.max')}\n p=op.CODE.parent/'capacity72.json';assert not p.exists();p.write_text(json.dumps(dict(before=before,after=after,sampled_peak_bytes=max(samples),samples=len(samples),interval_ms=20,elapsed_seconds=time.monotonic()-started,scope='entire operator invocation, container tmpfs and all databases included; sampled maximum not kernel maximum'),indent=2));p.chmod(0o600)\n",'/var/lib/postgresql/lajur-release-package72/code/config.json',p['config_sha256']]
log=q/'PACKAGE72-P2-EXACT500-stdout.private';err=q/'PACKAGE72-P2-EXACT500-stderr.private'
with log.open('xb')as stdout,err.open('xb')as stderr:
 os.chmod(log,0o600);os.chmod(err,0o600);proc=subprocess.Popen(args,stdout=stdout,stderr=stderr);r.update(status='OPERATOR_PROCESS_RUNNING',pid=proc.pid);out.write_text(json.dumps(r,indent=2))
 try:rc=proc.wait(timeout=110)
 except subprocess.TimeoutExpired:
  r.update(status='UNKNOWN_OPERATOR_STATUS_NO_RETRY');out.write_text(json.dumps(r,indent=2));raise
r.update(status='PASS_FORMAL_OPERATOR_SOURCE_TARGET_RESTORE'if rc==0 else'FAIL_OPERATOR_RECONCILE_NO_RETRY',exit_code=rc,stderr_bytes=err.stat().st_size)
if rc==0:r['result']=json.loads(log.read_text().splitlines()[-1])
out.write_text(json.dumps(r,indent=2));print(json.dumps(r));raise SystemExit(rc)
