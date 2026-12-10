"""Restart the owned, stopped functional fixture after exact label pins change."""
from pathlib import Path
import hashlib,io,json,subprocess,tarfile
from native_client import ROOT,DOCKER
F=ROOT/'docs/qa/paket-pemasok-lot71';out=F/'HTTP-RUNTIME-LABEL-RESTART.json';assert not out.exists()
old_path=F/'HTTP-RUNTIME-START.json';old_bytes=old_path.read_bytes();old=json.loads(old_bytes);stop=json.loads((F/'HTTP-RUNTIME-STOP-LABEL.json').read_text());current=json.loads((F/'HTTP-FIXTURE-CURRENT.json').read_text());assert stop['status']=='PASS_OWNED_FIXTURE_STOPPED'and current['status']=='PASS_FUNCTIONAL_FIXTURE_SCHEMA_EXACT'
assert old['container']==current['container'];cid=current['container'];build=json.loads((F/'RUST71-CACHED-c1d1dad6a72d.json').read_text());assert build['status']=='PASS_CACHED_LINUX_ARM_BUILD'
def run(args,body=None,timeout=35):
 r=subprocess.run(DOCKER+args,input=body,capture_output=True,timeout=timeout)
 if r.returncode:raise RuntimeError('Owned runtime operation failed: '+r.stderr.decode()[-1000:])
 return r.stdout
raw=run(['cp',build['container']+':/build/backend/target/release/lajur-api','-'])
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:')as t:
 a=[x for x in t.getmembers()if x.isfile()];assert len(a)==1;binary=t.extractfile(a[0]).read()
assert binary[:4]==b'\x7fELF'and binary[18:20]==b'\xb7\x00'
files={'bin/lajur-api':binary,'app/supplier_money_startup71.py':(ROOT/'rebuild/app/supplier_money_startup71.py').read_bytes()};pins=old['source_manifest']|{k:hashlib.sha256(v).hexdigest()for k,v in files.items()};sha=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest()
state=dict(status='BEFORE_OWNED_LABEL_RESTART',container=cid,database=current['database'],module=current['module'],previous_source_sha256=old['source_sha256'],source_sha256=sha,source_manifest=pins,workers_started=False,business_writes=0)
def save():out.write_text(json.dumps(state,indent=2)+'\n')
save();verify="""from pathlib import Path
import json,sys,hashlib
p=json.load(sys.stdin)
for pid in p['pids']:
 f=Path('/proc/'+str(pid)+'/status');assert not f.exists()or next(x for x in f.read_text().splitlines()if x.startswith('State:')).split()[1]=='Z'
assert all(hashlib.sha256((Path('/app')/n).read_bytes()).hexdigest()==v for n,v in p['manifest'].items())
"""
run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',verify],json.dumps(dict(pids=stop['pids'],manifest=old['source_manifest'])).encode())
stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as t:
 for n,b in files.items():
  m=tarfile.TarInfo(n);m.size=len(b);m.mode=0o755 if n=='bin/lajur-api'else 0o644;t.addfile(m,io.BytesIO(b))
run(['exec','-i',cid,'tar','-C','/app','-xf','-'],stream.getvalue());state['phase']='EXACT_DELTA_SOURCE_COPIED';save()
P=Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime');flags=json.loads((P/'pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags'];flags.update(LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1',LAJUR_SUPPLIER_MONEY71_ENABLED='1',LAJUR_SUPPLIER_MONEY71_POSTING='1')
assert all(flags['LAJUR_'+x+'_RUNNER_ENABLED']=='0'for x in ['BIAYA_DIMUKA','BIAYA_BERULANG','JURNAL_BERULANG','ASET_SUSUT'])
child=(P/'penerimaan-po/supervisor-native68-child3.py').read_text().replace("root=Path('/tmp/lajur-native68/runtime')","root=Path('/tmp/lajur-native68/runtime71')").replace("out=root/'supervisor-start3.json'","out=root/'supervisor-label71.json'").replace("env['HOME']='/';",'').replace("LAJUR_DB_NAME='lajur_penerimaan68_native'","LAJUR_DB_NAME='"+current['database']+"'").replace('supervisor3.private.log','supervisor-label71.private.log')
x=subprocess.run(DOCKER+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags,source_manifest=pins)).encode(),capture_output=True,timeout=35)
receipt=json.loads(run(['exec',cid,'cat','/tmp/lajur-native68/runtime71/supervisor-label71.json']));state.update(receipt,source_sha256=sha,database=current['database'],module=current['module'],binary_sha256=pins['bin/lajur-api']);save()
if x.returncode==0:
 archive=F/('HTTP-RUNTIME-START-HISTORY-'+hashlib.sha256(old_bytes).hexdigest()[:16]+'.json');assert not archive.exists();archive.write_bytes(old_bytes);old_path.write_text(json.dumps(state,indent=2)+'\n')
print(json.dumps({k:v for k,v in state.items()if k!='source_manifest'}));raise SystemExit(x.returncode)
