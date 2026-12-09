from pathlib import Path
import json,hashlib,subprocess,uuid
W=Path(__file__).resolve().parents[3];R=W/'docs/qa/dp-pembelian86';out=R/'RECOVERY70-NATIVE.json';intent=R/'RECOVERY70-INTENT.json';assert not out.exists()and not intent.exists()
lab=json.loads((R/'FRESH70-LAB.json').read_text());proof=json.loads((R/'OPERATOR70-FRESH-RUN.json').read_text());assert proof['status']=='PASS_FORMAL_OPERATOR_SOURCE_TARGET_RESTORE'and proof['container']==lab['container']
runner=(W/'backend/tests/fixtures/advances70_recovery_race.py').read_text();raw=dict(database='postgres',source_sha256='06c93a6119977f5e0941f8578bbddd45e3ed5fb6a559c69c6ff986b6911012b2',ids={k:str(uuid.uuid4())for k in ['product','line','order','order_event','order_request','dp','dp_event','dp_request']})
intent.write_text(json.dumps(dict(status='BEFORE_NATIVE_SYNTHETIC_RECOVERY_CASES',container=lab['container'],runner_sha256=hashlib.sha256(runner.encode()).hexdigest(),manifest=raw),indent=2)+'\n')
x=subprocess.run(['/usr/local/bin/docker','--context','desktop-linux','exec','-i',lab['container'],'/usr/local/bin/python','-B','-c',runner],input=json.dumps(raw),capture_output=True,text=True,timeout=40)
r=dict(status='STOP_RECONCILE'if x.returncode else'PASS_NATIVE_RECOVERY_CASES',exit_code=x.returncode,stdout=x.stdout[-3000:],stderr=x.stderr[-1600:]);out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r));raise SystemExit(x.returncode)
