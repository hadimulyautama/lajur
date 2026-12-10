"""Replace QA-only binary with exact default production-profile build in lab.
Drain only the owned supervisor, preserve source/binary receipts, no DB mutation.
"""
from pathlib import Path
import hashlib,io,json,subprocess,tarfile,sys
ROOT=Path(__file__).resolve().parents[2];F=ROOT/'docs/qa/payment_correction73';D=['/usr/local/bin/docker','--context','desktop-linux'];out=F/'HTTP-RUNTIME73-PRODUCTION-START.json';assert not out.exists()
old=json.loads((F/'HTTP-RUNTIME73-START.json').read_text());build=json.loads((F/'RUST73-AFTER-COLD-ARCHIVE.json').read_text());assert old['status']=='PASS_SUPERVISED_NONROOT_WEB_AND_RUST_RUNNING'and build['status']=='PASS_CACHED_LINUX_ARM_BUILD'
for n,h in build['pins'].items():assert hashlib.sha256((ROOT/n).read_bytes()).hexdigest()==h
cid=old['container'];assert cid=='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
def run(args,body=None,timeout=55):
 q=subprocess.run(D+args,input=body,capture_output=True,timeout=timeout)
 if q.returncode:raise RuntimeError(q.stderr.decode()[-1500:])
 return q.stdout
raw=run(['cp',build['container']+':/build/backend/target/release/lajur-api','-'])
with tarfile.open(fileobj=io.BytesIO(raw),mode='r:')as t:
 members=[m for m in t if m.isfile()];assert len(members)==1;binary=t.extractfile(members[0]).read()
assert binary[:4]==b'\x7fELF'and binary[18:20]==b'\xb7\x00';pin=hashlib.sha256(binary).hexdigest()
r=dict(old,status='INTENT_DRAIN_QA_RUNTIME_FOR_PRODUCTION_BINARY',previous_binary_sha256=old['binary_sha256'],binary_sha256=pin,binary_profile='Exact repository default release profile, offline locked native arm64',production_release_build='PASS',build_receipt='RUST73-AFTER-COLD-ARCHIVE.json')
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save();code='''from pathlib import Path
import os,signal,time,json,sys
p=json.load(sys.stdin);ids=[p['pid']]+[x['pid']for x in p['children']]
for pid in ids:
 f=Path('/proc/'+str(pid));assert f.exists()
 args=(f/'cmdline').read_bytes().decode().split(chr(0));assert '/app/start.py'in args or 'app.main:app'in args or '/app/bin/lajur-api'in args
 assert next(x for x in(f/'status').read_text().splitlines()if x.startswith('Uid:')).split()[1:]==['65532']*4
os.kill(p['pid'],signal.SIGTERM)
def alive(pid):
 f=Path('/proc/'+str(pid)+'/status')
 return f.exists()and next(x for x in f.read_text().splitlines()if x.startswith('State:')).split()[1]!='Z'
deadline=time.monotonic()+45
while any(alive(pid)for pid in ids)and time.monotonic()<deadline:time.sleep(.1)
assert not any(alive(pid)for pid in ids),'Owned runtime did not drain; no binary swap'
print(json.dumps(dict(status='PASS_OWNED_RUNTIME_DRAINED',pids=ids)))'''
r['drain']=json.loads(run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',code],json.dumps(old).encode()));r['phase']='OWNED_RUNTIME_DRAINED';save()
stream=io.BytesIO()
with tarfile.open(fileobj=stream,mode='w')as t:
 m=tarfile.TarInfo('lajur-api-production73');m.size=len(binary);m.mode=0o755;t.addfile(m,io.BytesIO(binary))
run(['exec','-i',cid,'tar','-C','/app/bin','-xf','-'],stream.getvalue())
code='''from pathlib import Path
import hashlib,json,sys
p=json.load(sys.stdin);root=Path('/app');assert all(hashlib.sha256((root/n).read_bytes()).hexdigest()==v for n,v in p['old']['source_manifest'].items())
assert hashlib.sha256((root/'bin/lajur-api-production73').read_bytes()).hexdigest()==p['new_pin']
saved=root/'bin/lajur-api-qa-opt0-73';assert not saved.exists();(root/'bin/lajur-api').rename(saved);(root/'bin/lajur-api-production73').rename(root/'bin/lajur-api')
print(json.dumps(dict(status='PASS_DEFAULT_RELEASE_BINARY_EXACT_SOURCE_UNCHANGED',previous_preserved=True)))'''
r['swap_binary']=json.loads(run(['exec','-i',cid,'/usr/local/bin/python','-B','-c',code],json.dumps(dict(old=old,new_pin=pin)).encode()));r['source_manifest']=dict(old['source_manifest'],**{'bin/lajur-api':pin});r['source_sha256']=hashlib.sha256(json.dumps(r['source_manifest'],sort_keys=True).encode()).hexdigest();r['phase']='PRODUCTION_BINARY_SWAPPED';save()
P=ROOT.parent/'lajur-kas-bank61-runtime';flags=json.loads((P/'pengadaan67/ui/APP67-UI-HANDOFF.json').read_text())['public_flags'];flags.update(LAJUR_RECEIVING_ENABLED='1',LAJUR_SEARCHSELECT_ENABLED='1',LAJUR_PURCHASING69_ENABLED='1',LAJUR_PURCHASING69_POSTING='1',LAJUR_PURCHASING70_ENABLED='1',LAJUR_PURCHASING70_POSTING='1',LAJUR_SUPPLIER_MONEY71_ENABLED='1',LAJUR_SUPPLIER_MONEY71_POSTING='1',LAJUR_PHYSICAL_LOTS72_ENABLED='1',LAJUR_PHYSICAL_LOTS72_POSTING='1')
assert all(flags['LAJUR_'+x+'_RUNNER_ENABLED']=='0'for x in('BIAYA_DIMUKA','BIAYA_BERULANG','JURNAL_BERULANG','ASET_SUSUT'))
child=(P/'penerimaan-po/supervisor-native68-child3.py').read_text().replace("root=Path('/tmp/lajur-native68/runtime')","root=Path('/tmp/lajur-native68/runtime73')").replace("out=root/'supervisor-start3.json'","out=root/'supervisor-production73.json'").replace("env['HOME']='/';",'').replace("LAJUR_DB_NAME='lajur_penerimaan68_native'","LAJUR_DB_NAME='"+old['database']+"'").replace('supervisor3.private.log','supervisor-production73.private.log')
x=subprocess.run(D+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(flags=flags,source_manifest=r['source_manifest'])).encode(),capture_output=True,timeout=40)
observed=json.loads(run(['exec',cid,'cat','/tmp/lajur-native68/runtime73/supervisor-production73.json']));r.update(observed);save();assert x.returncode==0
pointer=F/'HTTP-RUNTIME73-CURRENT.json';assert not pointer.exists();pointer.write_text(json.dumps(dict(receipt=out.name,source_sha256=r['source_sha256'],binary_sha256=pin),indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in('source_manifest','swap_binary')}))
