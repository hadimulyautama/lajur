"""Start the exact already-copied candidate against the isolated lot72 DB.
No DB migration/write, source replacement or background worker is performed.
"""
import hashlib,json,subprocess
from pathlib import Path
from native_client import ROOT,DOCKER
F=ROOT/'docs/qa/paket-pemasok-lot71';out=F/'HTTP-RUNTIME-LOT72-START.json';assert not out.exists()
old=json.loads((F/'HTTP-RUNTIME-START.json').read_text());stop=json.loads((F/'HTTP-RUNTIME-STOP-LOT72.json').read_text());db=json.loads((F/'LOT72-FIXTURE-CURRENT.json').read_text());cid=db['container']
assert cid==old['container']=='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5' and db['module'][1]=='6c41cdbdb4f33681a77713bc8cce4cb865c609a2fed5b1146c0ec9461d403698'
assert stop['status']=='PASS_OWNED_FIXTURE_STOPPED'and stop['source_sha256']==old['source_sha256']
def run(args,body=None,timeout=40):
 r=subprocess.run(DOCKER+args,input=body,capture_output=True,timeout=timeout)
 if r.returncode:raise RuntimeError(r.stderr.decode()[-1800:])
 return r.stdout
code="""import json,sys,hashlib
from pathlib import Path
p=json.load(sys.stdin)
for pid in p['pids']:
 f=Path('/proc/'+str(pid)+'/status');assert not f.exists()or next(x for x in f.read_text().splitlines()if x.startswith('State:')).split()[1]=='Z'
assert all(hashlib.sha256((Path('/app')/n).read_bytes()).hexdigest()==v for n,v in p['manifest'].items())
"""
run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',code],json.dumps(dict(pids=stop['pids'],manifest=old['source_manifest'])).encode())
s=dict(status='INTENT_START_NATIVE_LOT72_RUNTIME',container=cid,database=db['database'],module=db['module'],source_sha256=old['source_sha256'],source_manifest=old['source_manifest'],binary_sha256=old['binary_sha256'],workers_started=False,business_writes=0,lot72_enabled=True)
def save():out.write_text(json.dumps(s,indent=2)+'\n')
save();P=Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime');flags=json.loads((P/'pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags']
flags.update(LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1',LAJUR_SUPPLIER_MONEY71_ENABLED='1',LAJUR_SUPPLIER_MONEY71_POSTING='1',LAJUR_PHYSICAL_LOTS72_ENABLED='1',LAJUR_PHYSICAL_LOTS72_POSTING='1')
assert all(flags['LAJUR_'+x+'_RUNNER_ENABLED']=='0'for x in('BIAYA_DIMUKA','BIAYA_BERULANG','JURNAL_BERULANG','ASET_SUSUT'))
child=(P/'penerimaan-po/supervisor-native68-child3.py').read_text().replace("root=Path('/tmp/lajur-native68/runtime')","root=Path('/tmp/lajur-native68/runtime71')").replace("out=root/'supervisor-start3.json'","out=root/'supervisor-lot72.json'").replace("env['HOME']='/';",'').replace("LAJUR_DB_NAME='lajur_penerimaan68_native'","LAJUR_DB_NAME='"+db['database']+"'").replace('supervisor3.private.log','supervisor-lot72.private.log')
x=subprocess.run(DOCKER+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags,source_manifest=old['source_manifest'])).encode(),capture_output=True,timeout=40)
receipt=json.loads(run(['exec',cid,'cat','/tmp/lajur-native68/runtime71/supervisor-lot72.json']));s.update(receipt,source_sha256=old['source_sha256'],database=db['database'],module=db['module']);save()
print(json.dumps({k:v for k,v in s.items()if k!='source_manifest'}));raise SystemExit(x.returncode)
