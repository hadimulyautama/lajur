"""Restart only exact stopped fixture pair; preserve source and security guards."""
import json,hashlib,subprocess
from pathlib import Path
from native_client import ROOT,DOCKER
F=ROOT/'docs/qa/paket-pemasok-lot71';out=F/'HTTP-LOT72-RECONNECT-RESTART.json';assert not out.exists()
path=F/'HTTP-RUNTIME-LOT72-START.json';oldbytes=path.read_bytes();m=json.loads(oldbytes);stop=json.loads((F/'HTTP-LOT72-STOP-RESUME_CLOCK.json').read_text());assert stop['status']=='PASS_EXACT_OWNED_LOT72_STOP'and stop['source_sha256']==m['source_sha256']
assert m['module'][1]=='5a6ad0adafa0355823a802d53e5cf75ccb94affc5e1c3fed6cfd5d9caf48e0e1'
code="""import json,hashlib,sys
from pathlib import Path
p=json.load(sys.stdin)
for pid in p['pids']:
 f=Path('/proc/'+str(pid)+'/status');assert not f.exists()or next(x for x in f.read_text().splitlines()if x.startswith('State:')).split()[1]=='Z'
assert all(hashlib.sha256((Path('/app')/n).read_bytes()).hexdigest()==h for n,h in p['pins'].items())
print('PASS_EXACT_STOPPED_UNCHANGED_SOURCE')
"""
r=subprocess.run(DOCKER+['exec','-i',m['container'],'/usr/local/bin/python','-B','-c',code],input=json.dumps(dict(pids=stop['pids'],pins=m['source_manifest'])).encode(),capture_output=True,timeout=20);assert r.returncode==0,r.stderr.decode()[-800:]
s=dict(status='INTENT_RESTART_UNCHANGED_OWNED_QA_PAIR',source_sha256=m['source_sha256'],module=m['module'],container=m['container'],previous_pids=stop['pids'],business_writes=0,security_guards_changed=False)
out.write_text(json.dumps(s,indent=2)+'\n')
P=Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime');flags=json.loads((P/'pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags']
flags.update(LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1',LAJUR_SUPPLIER_MONEY71_ENABLED='1',LAJUR_SUPPLIER_MONEY71_POSTING='1',LAJUR_PHYSICAL_LOTS72_ENABLED='1',LAJUR_PHYSICAL_LOTS72_POSTING='1')
assert all(flags['LAJUR_'+x+'_RUNNER_ENABLED']=='0'for x in('BIAYA_DIMUKA','BIAYA_BERULANG','JURNAL_BERULANG','ASET_SUSUT'))
child=(P/'penerimaan-po/supervisor-native68-child3.py').read_text().replace("root=Path('/tmp/lajur-native68/runtime')","root=Path('/tmp/lajur-native68/runtime71')").replace("out=root/'supervisor-start3.json'","out=root/'supervisor-lot72-reconnect5a.json'").replace("env['HOME']='/';",'').replace("LAJUR_DB_NAME='lajur_penerimaan68_native'","LAJUR_DB_NAME='"+m['database']+"'").replace('supervisor3.private.log','supervisor-lot72-reconnect5a.private.log')
x=subprocess.run(DOCKER+['exec','-i',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags,source_manifest=m['source_manifest'])).encode(),capture_output=True,timeout=40)
r=subprocess.run(DOCKER+['exec',m['container'],'cat','/tmp/lajur-native68/runtime71/supervisor-lot72-reconnect5a.json'],capture_output=True,check=True)
s.update(json.loads(r.stdout),database=m['database'],source_manifest=m['source_manifest'],source_sha256=m['source_sha256'],module=m['module'],binary_sha256=m['binary_sha256']);out.write_text(json.dumps(s,indent=2)+'\n')
if x.returncode==0:
 archive=F/('HTTP-RUNTIME-LOT72-HISTORY-'+hashlib.sha256(oldbytes).hexdigest()[:16]+'.json');assert not archive.exists();archive.write_bytes(oldbytes);path.write_text(json.dumps(s,indent=2)+'\n')
print(json.dumps({k:v for k,v in s.items()if k!='source_manifest'}));raise SystemExit(x.returncode)
