"""Private source76 readiness candidate. Not mounted or activated by this module.
Metadata-only queries retain existing principal access and reject partial/drift.
Runtime promotion still needs independent System/reader/HTTP/recovery proof.
"""
import hashlib,json
from pathlib import Path
from . import pajak_pasangan_startup as prior
MODULE='0076_laporan_periode_aset'
REGISTRY_SHA='1e341390d08de1c94a4ba12dd664d3ccfdc8c34ef846631fc643f45b653e6bc5'
REFERENCE_SHA='e31caba401421d578580ec0bc24187ec3c339c57ea4b957950b3a1dedc84d59d'
REGISTRY_SQL_SHA='d4ba9031a1c5a43ea11c8c7e24ee3872bcf982fd885d5ac1c044a79a14816561'
REF_PATH=Path(__file__).with_name('next110_startup_reference.json')
SQL_PATH=Path(__file__).with_name('next110_registry.sql')
REGISTRY_SQL=SQL_PATH.read_text()
FOOTPRINT="SELECT to_regclass('lajur.peristiwa_periode_buku')IS NOT NULL OR to_regclass('lajur.revisi_penyesuaian_aset_kandidat')IS NOT NULL OR to_regprocedure('lajur._kontrak_shared_penyesuaian_aset()')IS NOT NULL OR to_regprocedure('lajur._cash_supplier71_projection(uuid,jsonb)')IS NOT NULL"
def reference():
 raw=REF_PATH.read_bytes()
 if hashlib.sha256(raw).hexdigest()!=REFERENCE_SHA:raise ValueError('Kontrak gabungan berubah.')
 return json.loads(raw)
def pinned():
 try:
  ref=reference()
  if not prior.pinned()or hashlib.sha256(SQL_PATH.read_bytes()).hexdigest()!=REGISTRY_SQL_SHA:return False
  if ref['module']!=MODULE or ref['registry_sha256']!=REGISTRY_SHA or len(ref['controlled_names'])!=119:return False
  checks=list(prior.catalogue_checks())
  if len(checks)!=len(ref['old75_query_expectations']):return False
  for(q,p,e),x in zip(checks,ref['old75_query_expectations']):
   if hashlib.sha256(q.encode()).hexdigest()!=x['query_sha256']or json.loads(json.dumps(p))!=x['params']or e!=x['baseline_expected']:return False
  return True
 except(OSError,ValueError,TypeError,KeyError):return False
def present(c):return prior.prior._presence(c.execute(FOOTPRINT).fetchone())
def catalogue_checks():
 ref=reference()
 for(q,p,_),x in zip(prior.catalogue_checks(),ref['old75_query_expectations']):yield q,p,x['successor_expected']
 yield REGISTRY_SQL,None,REGISTRY_SHA
def ready(c):
 return pinned()and present(c)and all(prior.prior._matches(c.execute(q,p).fetchone(),e)for q,p,e in catalogue_checks())
def feature_ready(c):
 return pinned()and present(c)and c.execute(REGISTRY_SQL).fetchone()==(REGISTRY_SHA,)
def expected_system_catalogue(c):
 if not ready(c):raise ValueError('Metadata skema gabungan belum terverifikasi.')
 ref=reference()
 item=next(x for x in ref['old75_query_expectations']if x['query_sha256']==prior.SYSTEM_QUERY_SHA)
 return item['successor_expected']
async def async_present(c):return prior.prior._presence(await(await c.execute(FOOTPRINT)).fetchone())
async def async_ready(c):
 if not pinned()or not await async_present(c):return False
 for q,p,e in catalogue_checks():
  if not prior.prior._matches(await(await c.execute(q,p)).fetchone(),e):return False
 return True
