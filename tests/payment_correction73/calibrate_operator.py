"""Calibrate only metadata/fact delta73 in owner BEGIN/ROLLBACK on source72.
Reuses the frozen snapshot/backup core already installed in the native fixture.
No financial write, actual migration commit, permissions change, or Beta action.
"""
from pathlib import Path
import hashlib,json,subprocess,sys
ROOT=Path(__file__).resolve().parents[2];OLD=ROOT.parent/'lajur-pemasok-lot-des9';sys.path[:0]=[str(ROOT/'rebuild/tools'),str(ROOT/'rebuild')]
from payment_correction73_source import assembled
sys.path.insert(0,str(OLD/'tests/supplier_money71'));from lot72_client import Client
from native_client import DOCKER
c=Client();raw,module,_,rows=assembled();out=ROOT/('docs/qa/payment_correction73/OPERATOR-CALIBRATION-'+module[1][:12]+'-postgres-snapshot.json');assert not out.exists()
r=dict(status='INTENT_OWNER_OPERATOR_CALIBRATION_ROLLBACK',database=c.manifest['database'],module=module,beta_touched=False,financial_writes=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save();code='''import sys,json,time,psycopg,hashlib
sys.path.insert(0,'/var/lib/postgresql/lajur-release-package72/code')
import package72_maintenance as previous
p=json.load(sys.stdin);core,_,_=previous.inherited().load_engine();shared=previous.shared
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname=p['database'],autocommit=True)as c:
 before=core.read_snapshot(c,time.monotonic()+60)
 assert len(before['tables'])==212 and before['tables']['migrasi_modul']['count']==69
 c.execute('BEGIN')
 try:
  c.execute(p['source'],prepare=False)
  c.execute('INSERT INTO lajur.migrasi_modul VALUES(%s,%s)',p['module'])
  # Production operator takes the post-snapshot on its separate postgres
  # connection; the DDL assembly intentionally uses SET LOCAL ROLE owner.
  # Metadata calibration must use the same postgres snapshot identity on both
  # sides, not compare a FORCE-RLS owner view with a postgres full snapshot.
  c.execute('RESET ROLE')
  after=core.snapshot(c,time.monotonic()+60)
 finally:c.execute('ROLLBACK')
 restored=core.read_snapshot(c,time.monotonic()+60);assert restored==before
assert len(after['tables'])==213 and after['tables']['migrasi_modul']['count']==70
assert set(after['tables'])==set(before['tables'])|{'koreksi_pembayaran73'}
for name,fact in before['tables'].items():
 if name!='migrasi_modul':assert after['tables'][name]==fact,name
assert after['tables']['koreksi_pembayaran73']==dict(count=0,sha256=hashlib.sha256(b'').hexdigest(),order='PK')
assert before['sequences']==after['sequences']and set(before['sequences'])==shared.SEQUENCES
assert before['database_locale']==after['database_locale']and before['data_hash_algorithm']==after['data_hash_algorithm']
delta=shared.metadata_delta(before,after)
print(json.dumps(dict(status='PASS_OPERATOR73_DELTA_CALIBRATION_ROLLBACK',before=before,after=after,source_metadata=shared.metadata_digest(before),target_metadata=shared.metadata_digest(after),delta=delta,delta_sha256=shared.canonical_sha(delta),source_restored_identical=True),default=str))'''
q=subprocess.run(DOCKER+['exec','-i','-u','postgres',c.manifest['container'],'/usr/local/bin/python','-B','-c',code],input=json.dumps(dict(database=c.manifest['database'],source=raw,module=module)).encode(),capture_output=True,timeout=70)
r.update(exit=q.returncode,stderr=q.stderr.decode()[-3000:]);save();assert q.returncode==0,r['stderr'];r.update(json.loads(q.stdout));save();print(json.dumps({k:r[k]for k in('status','module','source_metadata','target_metadata','delta_sha256','source_restored_identical')}))
