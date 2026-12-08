"""Exact purchase-VAT successor; incomplete metadata remains fail-closed."""
import hashlib,re
from . import aset_startup65 as prior
VERSION='0066_ppn_pembelian_aset'
PRIOR_MIGRATION_SHA=prior.MIGRATION_SHA
MIGRATION_SHA='80a64a5e09d6597234c2088cc6670d51caf06e67cb75cdfe37f4d4aeef36ebba'
EXPECTED='da3efdeb3ac72ed69bc700200651389b45c7a36e35d537af5e3821b186c05e06'
SYSTEM_AFTER='283e62ef07ae1ddf53a16501c8379a3191ea83c18456f227bf6ac70a10d71d7c'
CORE_AFTER=prior.CORE_AFTER
PRIOR_BEFORE={'f730bf7d1072d07aa35c7d3f340fb8d10870a68f82a87d6290b18c14c2b31514': '899a21c8803e1622de13f71b629e4421a19f897a29cbcbbb7a442c8a9d3195ec', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': 'd1fb6228032d6edd49a7b36465654932dc3113f10b89383fec33df2df2c7513a', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': 'c38ac86687e7394226bb21b587ee884754b53f17aca5e75d4b3978d9ad65d769', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': 'bccc2de8d2822f90899e5ed6776b609c5a448d7264117cca12f08d2051efe6c1', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': '7709a721aa0702593e701752da3d1d0ead1704545d84b8bef59c19514e26d565'}
PRIOR_AFTER={'f730bf7d1072d07aa35c7d3f340fb8d10870a68f82a87d6290b18c14c2b31514': '099ebea9f9cb6ea91a7ebac2c520f22f8b4ea7858fd3ac3845ce4f5479a55ece', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': '1547e356e516b707011e83c51bb8f854a69e015314251a429408d54bc2255307', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': '5a599c2938ebace4cbbeb8cc8c2af29e8ac5f2ce3dabb3901cdfe662217edf0c', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': '08d78d2105ee00c34aeaa7da02b3881dd55f0ffac0315633a551f3deeb1238d9', '7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': 'ffe5eac267be09370fdb3f670b37acdf5de164e21cb54d7a1aaaf8f17cf44b93'}
TABLES=prior.TABLES+('konteks_pajak_anak66',)
FUNCTIONS=prior.FUNCTIONS+('_pajak_item_pembelian66','registri_ppn_aset66','_snapshot_pembelian60')
CATALOG,n=re.subn(r'c.relname IN\([^)]*\)',"c.relname IN("+','.join("'"+x+"'"for x in sorted(TABLES))+")",prior.CATALOG,count=1)
if n!=1:raise RuntimeError('Prior table catalogue differs')
CATALOG,n=re.subn(r'p.proname IN\([^)]*\)',"p.proname IN("+','.join("'"+x+"'"for x in sorted(FUNCTIONS))+")",CATALOG,count=1)
if n!=1:raise RuntimeError('Prior function catalogue differs')
REGISTRY='SELECT lajur.registri_ppn_aset66()'
PRIOR_REGISTRY_SHA=hashlib.sha256(prior.REGISTRY.encode()).hexdigest()
FOOTPRINT="SELECT to_regclass('lajur.konteks_pajak_anak66')IS NOT NULL OR to_regprocedure('lajur.registri_ppn_aset66()')IS NOT NULL"
STARTUP_FOOTPRINT=FOOTPRINT+" OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0066_ppn_pembelian_aset')"

def digest(v):return type(v)is str and re.fullmatch('[0-9a-f]{64}',v)is not None

def pinned():
 observed={hashlib.sha256(q.encode()).hexdigest():e for q,p,e in prior.catalogue_checks()}
 return(prior.pinned()and prior.MIGRATION_SHA==PRIOR_MIGRATION_SHA and len(observed)==57 and bool(PRIOR_AFTER)and set(PRIOR_BEFORE)==set(PRIOR_AFTER)
  and all(observed.get(k)==v and digest(PRIOR_AFTER[k])for k,v in PRIOR_BEFORE.items())and observed.get(PRIOR_REGISTRY_SHA)==prior.MIGRATION_SHA
  and all(digest(v)for v in(MIGRATION_SHA,EXPECTED,SYSTEM_AFTER,CORE_AFTER)))
def installed(c):return c.execute(FOOTPRINT).fetchone()==(True,)
def catalogue_checks():
 for q,p,e in prior.catalogue_checks():
  key=hashlib.sha256(q.encode()).hexdigest()
  if key==PRIOR_REGISTRY_SHA:yield REGISTRY,None,MIGRATION_SHA
  else:yield q,p,PRIOR_AFTER.get(key,e)
 yield CATALOG,None,EXPECTED

def ready(c):return pinned()and installed(c)and all(c.execute(q,p).fetchone()==(e,)for q,p,e in catalogue_checks())
async def async_ready(c):
 if not pinned()or await(await c.execute(FOOTPRINT)).fetchone()!=(True,):return False
 for q,p,e in catalogue_checks():
  if await(await c.execute(q,p)).fetchone()!=(e,):return False
 return True

def expected_system_catalogue(c):
 present=c.execute(STARTUP_FOOTPRINT).fetchone()
 if present==(False,):return None
 if present!=(True,)or not ready(c):raise ValueError('Metadata PPN Pembelian Aset belum terverifikasi.')
 return SYSTEM_AFTER
