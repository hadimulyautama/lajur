"""Closed purchasing77 schema readiness, not a release or migration operator."""
import hashlib,json
from pathlib import Path
from . import next110_startup as prior
MODULE="0077_supplier_default_accounts"
REGISTRY_SHA="b9cb191cdea1d583658808fa06c9b5be80fda4856b6e667f6c8cad3bc6b6a535"
REFERENCE_SHA="a010be25fab8902e4ace1190ba137a94ca0caaebda1ffd78ead8a2b64758847c"
REGISTRY_SQL_SHA="e2c7a05df26840df7e113ad71fca2ada68ceb7a0d2066ef4e6c35c57b33b7e0b"
REF_PATH=Path(__file__).with_name("purchasing77_reference.json")
SQL_PATH=Path(__file__).with_name("purchasing77_registry.sql")
REGISTRY_SQL=SQL_PATH.read_text()
FOOTPRINT="SELECT to_regclass('lajur.profil_akun_pembelian77')IS NOT NULL OR to_regprocedure('lajur._baca_uang_muka_inti76_77(text,jsonb)')IS NOT NULL OR to_regprocedure('lajur._validasi_dp_pembelian77(uuid,text)')IS NOT NULL"
def reference():
 raw=REF_PATH.read_bytes()
 if hashlib.sha256(raw).hexdigest()!=REFERENCE_SHA:raise ValueError("Kontrak akun Pembelian berubah.")
 return json.loads(raw)
def pinned():
 try:
  ref=reference();checks=list(prior.catalogue_checks())
  if not prior.pinned()or hashlib.sha256(SQL_PATH.read_bytes()).hexdigest()!=REGISTRY_SQL_SHA:return False
  if(ref["module"]!=MODULE or ref["registry_sha256"]!=REGISTRY_SHA or len(ref["controlled_names"])!=132 or len(set(ref["controlled_names"]))!=132):return False
  if len(checks)!=72 or len(ref["checks"])!=71 or checks[-1]!=(prior.REGISTRY_SQL,None,prior.REGISTRY_SHA):return False
  for(q,p,e),x in zip(checks[:-1],ref["checks"]):
   if(hashlib.sha256(q.encode()).hexdigest()!=x["query_sha256"]or hashlib.sha256(json.dumps(p,sort_keys=True).encode()).hexdigest()!=x["params_sha256"]or e!=x["baseline_expected"]or x["successor_expected"]is None):return False
  return True
 except(OSError,ValueError,TypeError,KeyError):return False
def present(c):return prior.prior.prior._presence(c.execute(FOOTPRINT).fetchone())
def catalogue_checks():
 ref=reference()
 for(q,p,_),x in zip(prior.catalogue_checks(),ref["checks"]):yield q,p,x["successor_expected"]
 # Do not accept the old76 registry's expected NULL. Replace it with the
 # independently pinned132-object source77 query and strict75/74 marker bridge.
 yield REGISTRY_SQL,None,REGISTRY_SHA
def ready(c):
 return pinned()and present(c)and all(prior.prior.prior._matches(c.execute(q,p).fetchone(),e)for q,p,e in catalogue_checks())
def feature_ready(c):
 return pinned()and present(c)and c.execute(REGISTRY_SQL).fetchone()==(REGISTRY_SHA,)
def expected_system_catalogue(c):
 if not ready(c):raise ValueError("Metadata Pembelian belum terverifikasi.")
 item=next(x for x in reference()["checks"]if x["query_sha256"]==prior.prior.SYSTEM_QUERY_SHA)
 return item["successor_expected"]
async def async_present(c):return prior.prior.prior._presence(await(await c.execute(FOOTPRINT)).fetchone())
async def async_ready(c):
 if not pinned()or not await async_present(c):return False
 for q,p,e in catalogue_checks():
  if not prior.prior.prior._matches(await(await c.execute(q,p)).fetchone(),e):return False
 return True
