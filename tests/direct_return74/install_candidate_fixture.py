"""One exact owned fixture only. No Railway, runtime identities or permission edits."""
from pathlib import Path
import argparse,json,sys,hashlib,subprocess,re
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';sys.path.insert(0,str(W/'rebuild/tools'))
from financial74_bundle import fixture_migration
parser=argparse.ArgumentParser();parser.add_argument('--manifest-name',default='FIXTURE74-SOURCE73-catalogue1.json');parser.add_argument('--receipt-prefix',default='CANDIDATE74-FIXTURE-INSTALL');args=parser.parse_args();assert re.fullmatch(r'FIXTURE74-SOURCE73(?:-[a-z0-9-]+)?\.json',args.manifest_name)and re.fullmatch(r'CANDIDATE74-[A-Z0-9-]+',args.receipt_prefix);mfile=Q/args.manifest_name;m=json.loads(mfile.read_text());assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74';o=Q/(args.receipt_prefix+'.json');assert not o.exists(),'Reconcile outcome before retry'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];labels=meta['Config']['Labels'];assert labels['lajur.fixture']=='synthetic'and labels['lajur.owner']=='root'and labels['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'and not meta['HostConfig']['PortBindings']
sql=fixture_migration();r=dict(status='INTENT_EXACT_CANDIDATE74_OWNED_FIXTURE',container=m['container'],operation=m['operation'],sql_sha256=hashlib.sha256(sql.encode()).hexdigest(),beta_touched=False,full_ci=False,release_approved=False);o.write_text(json.dumps(r,indent=2)+'\n')
p=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=sql,text=True,capture_output=True,timeout=120)
o.with_suffix('.stdout.log').write_text(p.stdout);o.with_suffix('.stderr.log').write_text(p.stderr);r.update(exit=p.returncode,stdout_sha256=hashlib.sha256(p.stdout.encode()).hexdigest(),stderr_sha256=hashlib.sha256(p.stderr.encode()).hexdigest(),status='PASS_EXACT_CANDIDATE74_FIXTURE_INSTALL_ONLY'if p.returncode==0 else'FAIL_STOP_RECONCILE_INSTALL');o.write_text(json.dumps(r,indent=2)+'\n')
if p.returncode==0:m['status']='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION';m['install_receipt']=str(o);mfile.write_text(json.dumps(m,indent=2)+'\n')
print(json.dumps(r));print(p.stderr[:1600]);raise SystemExit(p.returncode)
