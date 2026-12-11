"""Recovery-unit tests only; no browser, network, PostgreSQL or full CI."""
from pathlib import Path
import hashlib,json,subprocess,tempfile,shutil
W=Path(__file__).resolve().parents[2];F=W/'frontend';Q=W/'docs/qa/direct_return74'
pins={str(p.relative_to(W)):hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted((F/'src').rglob('*'))if p.is_file()};sha=hashlib.sha256(json.dumps(pins,sort_keys=True).encode()).hexdigest();out=Q/f'FRONTEND-SALES-RETURN74-{sha[:12]}.json';assert not out.exists()
cache=Path(tempfile.mkdtemp(prefix='lajur-sales-return74-vitest-'));assert cache.is_dir()and not cache.is_symlink()
tests=['src/sales-returns/Recovery.test.ts','src/sales-returns/ReturnForm.test.tsx','src/sales-returns/RecoveryView.test.tsx','src/sales-returns/App.test.tsx','src/components/PagedTransactions.test.tsx'];r=dict(status='INTENT_RECOVERY_UNIT_DELTA',source_sha256=sha,pins=pins,tests=tests,cache=str(cache),full_ci=False,postgres_tested=False,real_browser_tested=False,http_tested=False);out.write_text(json.dumps(r,indent=2)+'\n');log=out.with_suffix('.log')
try:
 with log.open('xb')as f:
  x=subprocess.run(['/Users/wahidnurhani/.nvm/versions/node/v22.23.2/bin/node',str(F/'node_modules/.bin/vitest'),'run','--maxWorkers=1','--no-cache','--fsModuleCachePath',str(cache),*tests],cwd=F,stdout=f,stderr=subprocess.STDOUT,timeout=100)
 r.update(status='PASS_RECOVERY_UNIT_DELTA'if x.returncode==0 else'FAIL_RECOVERY_UNIT_DELTA',exit=x.returncode,log_sha256=hashlib.sha256(log.read_bytes()).hexdigest())
finally:
 assert cache.name.startswith('lajur-sales-return74-vitest-')and cache.is_dir()and not cache.is_symlink();shutil.rmtree(cache);r['cache_removed']=not cache.exists();out.write_text(json.dumps(r,indent=2)+'\n')
print(log.read_text()[-4500:]);print(json.dumps({k:v for k,v in r.items()if k!='pins'}));raise SystemExit(r['exit'])
