"""Schema77 successor readiness, retaining every canonical predecessor check.
No installation, authentication, role change or approval is provided here.
"""
import hashlib,json
from functools import lru_cache
from pathlib import Path
from .static_proof import once
MODULE='0077_pembelian_terpadu'
CONTRACT='050444962c1e3253558ad7aceef24e227840eed0fbd78433f215387a20a6b8d8'
REGISTRY_SHA='8e077083efa03e74d5f716e36a67eb9fdbfa197725ca703acb848b13ef62a0e5'
PREDECESSOR_REFERENCE_SHA='df9217cf857ab3ae3970e74f3f1e49259154861b71641a9ce9783ed926bb001a'
REFERENCE_SHA='61398a15618a210ff02c97bf4b0d1c93218b16df9540437afafdd68d3738afd9'
REGISTRY_SQL_SHA='bb4718ebce523a58aed7873f5f5b579b29120b088e43426dce878bfea2593ae6'
REF_PATH=Path(__file__).with_name('combined77_startup435_reference.json')
SQL_PATH=Path(__file__).resolve().parents[1]/'release'/'combined76_registry.sql'
if not SQL_PATH.is_file():
 # A source checkout keeps the same file, pinned by the same hash, with the API.
 SQL_PATH=Path(__file__).resolve().parents[2]/'backend/src/persistence/dao/combined76_registry.sql'
FOOTPRINT="SELECT to_regclass('lajur.sumber_adopsi_serah77')IS NOT NULL OR to_regclass('lajur.unit_adopsi_serah77')IS NOT NULL OR to_regclass('lajur.kebijakan_pembelian77')IS NOT NULL"
def _prior():
 from . import next110_startup as prior
 return prior
def reference():
 raw=REF_PATH.read_bytes()
 if hashlib.sha256(raw).hexdigest()!=REFERENCE_SHA:raise ValueError('Kontrak pembelian gabungan berubah.')
 return json.loads(raw)
def validate_inputs(checks,predecessor,ref):
 items=ref['query_expectations']
 if ref['module']!=MODULE or ref['contract_sha256']!=CONTRACT:return False
 if ref['predecessor_reference_sha256']!=PREDECESSOR_REFERENCE_SHA:return False
 if len(checks)!=len(predecessor)or len(checks)!=len(items)or len(items)!=71:return False
 for(q,p,e),old,new in zip(checks,predecessor,items):
  query_sha=hashlib.sha256(q.encode()).hexdigest()
  if not(query_sha==old['query_sha256']==new['query_sha256']
     and json.loads(json.dumps(p))==old['params']==new['params']
     and e==old['baseline_expected']==new['baseline_expected']
     and old['successor_expected']==new['predecessor_expected']
     and type(new['successor_expected'])is type(e)):return False
  value=new['successor_expected']
  if type(value)in(dict,list):
   # Retain the existing structured Sales metadata expectation unchanged.
   if value!=new['predecessor_expected']:return False
  elif not(type(value)is bool or(type(value)is str and len(value)==64 and all(c in '0123456789abcdef'for c in value))):return False
 return True
@once
def pinned():
 try:
  ref=reference()
  if hashlib.sha256(SQL_PATH.read_bytes()).hexdigest()!=REGISTRY_SQL_SHA:return False
  prior=_prior()
  if prior.REFERENCE_SHA!=PREDECESSOR_REFERENCE_SHA or not prior.pinned():return False
  return validate_inputs(list(prior.prior.catalogue_checks()),prior.reference()['old75_query_expectations'],ref)
 except(OSError,ValueError,TypeError,KeyError,ImportError):return False
def present(c):return _prior().prior.prior._presence(c.execute(FOOTPRINT).fetchone())
async def async_present(c):return _prior().prior.prior._presence(await(await c.execute(FOOTPRINT)).fetchone())
def catalogue_checks():yield from _catalogue_checks()
@lru_cache(maxsize=1)
def _catalogue_checks():return tuple(_read_checks())
def _read_checks():
 prior=_prior();ref=reference()
 for(q,p,_),item in zip(prior.prior.catalogue_checks(),ref['query_expectations']):
  yield q,p,item['successor_expected']
 yield SQL_PATH.read_text(),None,REGISTRY_SHA
def ready(c):
 prior=_prior()
 return pinned()and present(c)and all(prior.prior.prior._matches(c.execute(q,p).fetchone(),e)for q,p,e in catalogue_checks())
async def async_ready(c):
 prior=_prior()
 if not pinned()or not await async_present(c):return False
 for q,p,e in catalogue_checks():
  if not prior.prior.prior._matches(await(await c.execute(q,p)).fetchone(),e):return False
 return True
def feature_ready(c):
 # Preserve narrow hot-path validation; complete inherited checks stay in ready().
 return pinned()and present(c)and c.execute(SQL_PATH.read_text()).fetchone()==(REGISTRY_SHA,)
def expected_system_catalogue(c):
 if not ready(c):raise ValueError('Metadata pembelian gabungan belum terverifikasi.')
 key=_prior().prior.SYSTEM_QUERY_SHA
 return next(x['successor_expected']for x in reference()['query_expectations']if x['query_sha256']==key)
