"""Genuine A/B TLS metadata observations; strict observed-value consumer replay."""
import hashlib,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'rebuild'),str(ROOT/'rebuild/tools')]
from app import payment_correction_startup73 as spec,lot_startup72 as lot,supplier_money_startup71 as money,aset_gate62 as assets
from app.health_catalogue import HealthCatalogue,_key
from client import Client
from biaya69_bundle import bind
from payment_correction73_source import assembled
class Row:
 def __init__(self,v):self.v=v
 def fetchone(self):return(self.v,)
class Observed:
 def __init__(self,values):self.values=values;self.used=[]
 def execute(self,q,p=None):
  k=hashlib.sha256(bind(q,p).encode()).hexdigest();self.used.append(k)
  if k not in self.values:raise AssertionError('Unobserved query:'+k)
  return Row(self.values[k])
c=Client();module=assembled()[1];assert spec.pinned()and module==[spec.VERSION,spec.MIGRATION_SHA]
args=sys.argv[1:];assert args in([],['4']);version='4'if args else'3'
f=ROOT/('docs/qa/payment_correction73/NATIVE-READINESS-v'+version+'.json');assert not f.exists()
assert c.manifest['database'].endswith('_v'+version)
checks=list(spec.catalogue_checks());assert len({q for q,p,e in checks})==len(checks)
raw=[(q,p)for q,p,e in checks]+[(q,None)for q in(spec.FOOTPRINT,spec.AVAILABLE,lot.FOOTPRINT,lot.AVAILABLE,money.FOOTPRINT,assets.FOOTPRINT)]
queries={hashlib.sha256(bind(q,p).encode()).hexdigest():bind(q,p)for q,p in raw}
r=dict(status='INTENT_NATIVE_METADATA73',database=c.manifest['database'],module=module,roles={},beta_touched=False)
def save():f.write_text(json.dumps(r,indent=2)+'\n')
save()
try:
 for who in('a','b'):
  start=time.monotonic();values=c.metadata_batch(list(queries.items()),who)
  for q,p,e in checks:
   observed=values[hashlib.sha256(bind(q,p).encode()).hexdigest()]
   assert type(observed)is type(e)and observed==e,hashlib.sha256(q.encode()).hexdigest()
  connection=Observed(values)
  for consumer in(spec,lot,money):assert consumer.ready(connection)
  assert assets.contract(connection)is spec
  assert assets.ready(connection)and assets.system_catalogue(connection)==spec.SYSTEM_AFTER
  assert money.expected_system_catalogue(connection)==spec.SYSTEM_AFTER
  assert assets.worker_ready(connection)and assets.health_readiness(connection)==(True,True,True)
  cached=HealthCatalogue(connection,checks);assert assets.ready(cached)and assets.system_catalogue(cached)==spec.SYSTEM_AFTER
  assert cached.allowed=={_key(q,p)for q,p,e in checks}
  r['roles'][who]=dict(checks=len(checks),queries=len(queries),seconds=time.monotonic()-start,observations=values,consumer_replay='PASS_OBSERVED_ONLY',tls_verify_full=True);save()
 r.update(status='PASS_NATIVE73_METADATA_AND_CONSUMER_REPLAY',limitations=['Not HTTP process startup, browser or hosted Beta','No financial writes']);save();print(json.dumps(dict(status=r['status'],checks_per_role=len(checks),roles=['a','b'])))
except BaseException as e:r.update(status='STOP_NATIVE_METADATA73',error=str(e));save();raise
