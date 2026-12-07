"""Owned networkless source-only exact#71 fixture. Never reset or hosted.
First verified59, then official source0060 renderer, no bank draft yet.
"""
import sys,json,hashlib,subprocess
from pathlib import Path
from types import SimpleNamespace
sys.path[:0]=['/candidate/rebuild/qa/kas-bank-des7','/candidate/rebuild','/candidate/rebuild/tools','/candidate/rebuild/qa/penjualan47']
import pg59_fixture as base
import recovery56_check as recovery
from app import biaya_berulang59_startup as source,pembelian_ppn60_startup as target,penjualan47_startup as sales
from migrasi_indeks_buku_besar import BASE_CATALOG,EXPECTED_BASE,INDEX_READY
OUT=Path('/tmp/kasbank60');ROOT=Path('/candidate/rebuild')
def connect(user='postgres'):return base.connect(user)
def capture():
 with connect()as c:
  with c.transaction():
   c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');c.execute('SET LOCAL TIME ZONE UTC');c.execute("SET LOCAL DateStyle TO 'ISO, MDY'")
   return recovery.capture(c,SimpleNamespace(CATALOG=source.CATALOG,MIGRATION_PINS=sales.MIGRATION_PINS),expected_table_count=142)
def main():
 if OUT.exists():raise RuntimeError('Destination exists; inspect receipts, never reset/retry blindly')
 OUT.mkdir(mode=0o700);base.OUT=OUT/'baseline59';base.bootstrap()
 from pembelian60_bundle import migration
 raw=migration();digest=hashlib.sha256(raw.encode()).hexdigest();assert digest=='20398a20e987ad3bcf5d844f1ef5e25e1cf12d1d9728f0890c542c5faba9f07d'
 before=capture();(OUT/'before60.private.json').write_text(json.dumps(before,default=str));(OUT/'migration60.sql').write_text(raw)
 (OUT/'apply60-intent.json').write_text(json.dumps(dict(renderer_sha256=digest,baseline='eeb26afecb29498e1ed0118948e0d288a8a1d7ec',scope='owned synthetic only')))
 r=subprocess.run(['psql','-X','-h','/var/run/postgresql','-U','postgres','-d','postgres','-v','ON_ERROR_STOP=1','-f',str(OUT/'migration60.sql')],capture_output=True,text=True)
 (OUT/'apply60.out').write_text(r.stdout);(OUT/'apply60.err').write_text(r.stderr)
 if r.returncode:raise RuntimeError('Official60 apply failed; inspect destination before any retry')
 with connect()as c:
  checks=[dict(query_sha256=hashlib.sha256(q.encode()).hexdigest(),ok=c.execute(q,p).fetchone()==(e,))for q,p,e in target.catalogue_checks()];assert len(checks)==49 and all(r['ok']for r in checks)
  assert c.execute(BASE_CATALOG).fetchone()==(EXPECTED_BASE,)and c.execute(INDEX_READY).fetchone()==(True,)
  registry=c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi').fetchall();assert len(registry)==57
 after=capture()
 for name,v in before['tables'].items():
  if name!='migrasi_modul':assert after['tables'][name]==v,name
 for k in('sequences','ledger','journal_balances','cost_pools','global_roles'):assert after[k]==before[k],k
 result=dict(status='PASS_EXACT71_SCHEMA0060_BASELINE',source='eeb26afecb29498e1ed0118948e0d288a8a1d7ec',postgres='180007',locale=['en_US.utf8','en_US.utf8'],tables=142,sequences=4,registry=registry,catalogue_checks=checks,core=EXPECTED_BASE,renderer60_sha256=digest,old_facts_preserved=True,hosted=False,full_ci=False)
 (OUT/'baseline60-result.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items()if k not in('registry','catalogue_checks')}))
if __name__=='__main__':main()
