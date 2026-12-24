"""Private source76 readiness candidate. Not mounted or activated by this module.
Metadata-only queries retain existing principal access and reject partial/drift.
Runtime promotion still needs independent System/reader/HTTP/recovery proof.
"""
import hashlib,json
from pathlib import Path
from . import pajak_pasangan_startup as prior
MODULE='0076_laporan_periode_aset'
REGISTRY_SHA='7819e3f47cb87bbea4f5ff5c17376f0b49ab243682d81d961afc5becedaf1a4a'
REFERENCE_SHA='df9217cf857ab3ae3970e74f3f1e49259154861b71641a9ce9783ed926bb001a'
REGISTRY_SQL_SHA='1a6fdbb5b84aba51e4a6a311d560a4142b35756fb81c3f130f6a6c4a41bb06f3'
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
  if ref['module']!=MODULE or ref['registry_sha256']!=REGISTRY_SHA or len(ref['controlled_names'])!=120:return False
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
 from . import combined77_startup435 as successor
 if successor.present(c):return successor.ready(c)
 return pinned()and present(c)and all(prior.prior._matches(c.execute(q,p).fetchone(),e)for q,p,e in catalogue_checks())
def feature_ready(c):
 from . import combined77_startup435 as successor
 if successor.present(c):return successor.feature_ready(c)
 return pinned()and present(c)and c.execute(REGISTRY_SQL).fetchone()==(REGISTRY_SHA,)
def expected_system_catalogue(c):
 from . import combined77_startup435 as successor
 if successor.present(c):return successor.expected_system_catalogue(c)
 if not ready(c):raise ValueError('Metadata skema gabungan belum terverifikasi.')
 ref=reference()
 item=next(x for x in ref['old75_query_expectations']if x['query_sha256']==prior.SYSTEM_QUERY_SHA)
 return item['successor_expected']
async def async_present(c):return prior.prior._presence(await(await c.execute(FOOTPRINT)).fetchone())
async def async_ready(c):
 from . import combined77_startup435 as successor
 if await successor.async_present(c):return await successor.async_ready(c)
 if not pinned()or not await async_present(c):return False
 for q,p,e in catalogue_checks():
  if not prior.prior._matches(await(await c.execute(q,p)).fetchone(),e):return False
 return True
