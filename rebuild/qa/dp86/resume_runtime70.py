from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[3];R=W/'docs/qa/dp-pembelian86';out=R/'RUNTIME70-START2.json';assert not out.exists()
prior=json.loads((R/'RUNTIME70-START.json').read_text());assert prior['status']=='FAIL_STOP_RECONCILE'and prior['business_writes']==0
D=['/usr/local/bin/docker','--context','desktop-linux'];cid=prior['container'];name='lajur_dp70_runtime_final'
def run(args,body=None,timeout=35):
 x=subprocess.run(D+args,input=body,capture_output=True,timeout=timeout)
 if x.returncode:raise RuntimeError('Fixture step failed; private stderr bytes='+str(len(x.stderr)))
 return x.stdout
clone='''import sys,json,time
from pathlib import Path
sys.path[:0]=['/tmp/qa-deps','/var/lib/postgresql/lajur-release-advances70/code']
import maintenance_core as core
p=Path('/proc/261/status');assert not p.exists()or next(x for x in p.read_text().splitlines()if x.startswith('State:')).split()[1]=='Z'
with core.connect()as c:
 assert c.execute("SELECT count(*)FROM pg_database WHERE datname='lajur_dp70_runtime_final'").fetchone()==(0,)
 assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE datname='postgres'AND pid<>pg_backend_pid()AND backend_type='client backend'").fetchone()==(0,)
 source=core.read_snapshot(c,time.monotonic()+20)
 c.execute('CREATE DATABASE lajur_dp70_runtime_final TEMPLATE postgres')
with core.connect('lajur_dp70_runtime_final')as c:assert core.read_snapshot(c,time.monotonic()+20)==source
print(json.dumps(dict(status='PASS_OWNED_RUNTIME_CLONE_EXACT',name='lajur_dp70_runtime_final',tables=len(source['tables']),source_untouched=True)))
'''
r=dict(status='BEFORE_RUNTIME_CLONE',container=cid,reason='API intentionally rejects generic postgres outside dedicated Beta; use named synthetic database, do not weaken guard');out.write_text(json.dumps(r,indent=2)+'\n')
r['clone']=json.loads(run(['exec','-i',cid,'gosu','postgres','/usr/local/bin/python','-B','-c',clone]));out.write_text(json.dumps(r,indent=2)+'\n')
P=Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime');flags=json.loads((P/'pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags'];flags.update(LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1')
child=(P/'penerimaan-po/supervisor-native68-child3.py').read_text().replace("out=root/'supervisor-start3.json'","out=root/'supervisor-start70-2.json'").replace("LAJUR_DB_NAME='lajur_penerimaan68_native'","LAJUR_DB_NAME='"+name+"'").replace('supervisor3.private.log','supervisor70-2.private.log')
x=subprocess.run(D+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags,source_manifest=prior['source_manifest'])).encode(),capture_output=True,timeout=35)
r.update(json.loads(run(['exec',cid,'cat','/tmp/lajur-native68/runtime/supervisor-start70-2.json'])),source_fingerprint=prior['source_fingerprint'],database=name);out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k!='source_manifest'}));raise SystemExit(x.returncode)
