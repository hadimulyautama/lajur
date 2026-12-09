from pathlib import Path
import json,subprocess,os
q=Path(__file__).resolve().parents[3]/'docs/qa/dp-pembelian86';p=json.loads((q/'OPERATOR70-READERFINAL-PREPARE.json').read_text());assert p['status']=='PASS_SEALED_FIXTURE_OPERATOR_READY_NOT_RUN'
out=q/'OPERATOR70-READERFINAL-RUN.json';assert not out.exists();r=dict(status='BEFORE_ONE_SEALED_SYNTHETIC_OPERATOR',operation=p['operation'],container=p['container'],source_commit=p['source_commit'],config_sha=p['config_sha'],full_ci=False);out.write_text(json.dumps(r,indent=2))
args=['/usr/local/bin/docker','--context','desktop-linux','exec','-e','LAJUR_ADVANCES70_OPERATOR_FIXTURE=SYNTHETIC_CORE_ONLY','-e','PYTHONPATH=/tmp/qa-deps',p['container'],'gosu','postgres','python','-B','-c',"import sys,threading,time,json\nfrom pathlib import Path\nsys.path.insert(0,'/var/lib/postgresql/lajur-release-advances70/code')\nimport advances70_maintenance as op\nsys.argv=['advances70_maintenance.py',*sys.argv[1:]]\nmem=Path('/sys/fs/cgroup');before={k:(mem/k).read_text().strip()for k in('memory.max','memory.events','cpu.max')};samples=[];stop=threading.Event();started=time.monotonic()\ndef monitor():\n while not stop.is_set():samples.append(int((mem/'memory.current').read_text()));stop.wait(.02)\nt=threading.Thread(target=monitor,daemon=True);t.start()\ntry:op.main()\nfinally:\n stop.set();t.join(timeout=1);after={k:(mem/k).read_text().strip()for k in('memory.max','memory.events','cpu.max')}\n p=op.CODE.parent/'capacity70.json';assert not p.exists();p.write_text(json.dumps(dict(before=before,after=after,sampled_peak_bytes=max(samples),samples=len(samples),interval_ms=20,elapsed_seconds=time.monotonic()-started,scope='entire operator invocation, container tmpfs and all databases included; sampled maximum not kernel maximum'),indent=2));p.chmod(0o600)\n",'/var/lib/postgresql/lajur-release-advances70/code/config.json',p['config_sha']]
log=q/'OPERATOR70-READERFINAL-stdout.private';err=q/'OPERATOR70-READERFINAL-stderr.private'
with log.open('xb')as stdout,err.open('xb')as stderr:
 os.chmod(log,0o600);os.chmod(err,0o600);proc=subprocess.Popen(args,stdout=stdout,stderr=stderr);r.update(status='OPERATOR_PROCESS_RUNNING',pid=proc.pid);out.write_text(json.dumps(r,indent=2))
 try:rc=proc.wait(timeout=110)
 except subprocess.TimeoutExpired:
  r.update(status='UNKNOWN_OPERATOR_STATUS_NO_RETRY');out.write_text(json.dumps(r,indent=2));raise
r.update(status='PASS_FORMAL_OPERATOR_SOURCE_TARGET_RESTORE'if rc==0 else'FAIL_OPERATOR_RECONCILE_NO_RETRY',exit_code=rc,stderr_bytes=err.stat().st_size)
if rc==0:r['result']=json.loads(log.read_text().splitlines()[-1])
out.write_text(json.dumps(r,indent=2));print(json.dumps(r));raise SystemExit(rc)
