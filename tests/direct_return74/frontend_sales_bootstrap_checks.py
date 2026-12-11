"""Only new standalone bootstrap and production asset build; reuse31 UI tests."""
from pathlib import Path
import hashlib,json,subprocess,tempfile,shutil,argparse
W=Path(__file__).resolve().parents[2];F=W/'frontend';Q=W/'docs/qa/direct_return74';node='/Users/wahidnurhani/.nvm/versions/node/v22.23.2/bin/node'
pins={str(p.relative_to(W)):hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted((F/'src').rglob('*'))if p.is_file()};pins['frontend/vite.config.ts']=hashlib.sha256((F/'vite.config.ts').read_bytes()).hexdigest();sha=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest()
parser=argparse.ArgumentParser();parser.add_argument('--presentation-only',action='store_true');args=parser.parse_args()
o=Q/(('FRONTEND-RETUR74-PRESENTATION-'if args.presentation_only else'FRONTEND-RETUR74-BOOTSTRAP-')+sha[:12]+'.json');assert not o.exists();cache=Path(tempfile.mkdtemp(prefix='lajur-retur74-bootstrap-'));log=o.with_suffix('.log');r=dict(status='RUNNING_NEW_BOOTSTRAP_ONLY',source_sha256=sha,pins=pins,full_ci=False,reused_previous_ui_tests=31,unit_scope='presentation delta'if args.presentation_only else'bootstrap',postgres_tested=False,browser_tested=False,commands=[])
def save():o.write_text(json.dumps(r,indent=2)+'\n')
save()
try:
 with log.open('xb')as f:
  commands=[['vitest','run','--maxWorkers=1','--no-cache','--fsModuleCachePath',str(cache),*(['src/sales-returns/App.test.tsx','src/sales-returns/ReturnForm.test.tsx','-t','presentation delta']if args.presentation_only else['src/sales-returns/Bootstrap.test.tsx'])],['tsc','--noEmit'],['vite','build']]
  for cmd in commands:
   entry=F/'node_modules/.bin'/cmd[0];x=subprocess.run([node,str(entry),*cmd[1:]],cwd=F,stdout=f,stderr=subprocess.STDOUT,timeout=100);r['commands'].append(dict(command=cmd,exit=x.returncode));save()
   if x.returncode:break
 r['status']='PASS_BOOTSTRAP_TYPESCRIPT_VITE_BUILD'if all(x['exit']==0 for x in r['commands'])and len(r['commands'])==3 else'FAIL_BOOTSTRAP_OR_BUILD'
 if r['status'].startswith('PASS_'):
  r['dist_pins']={str(p.relative_to(F/'dist')):hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted((F/'dist').rglob('*'))if p.is_file()}
finally:
 assert cache.name.startswith('lajur-retur74-bootstrap-')and cache.is_dir()and not cache.is_symlink();shutil.rmtree(cache);r['cache_removed']=not cache.exists();r['log_sha256']=hashlib.sha256(log.read_bytes()).hexdigest();save()
print(log.read_text()[-4200:]);print(json.dumps({k:v for k,v in r.items()if k not in ['pins','dist_pins']}));raise SystemExit(0 if r['status'].startswith('PASS_')else 1)
