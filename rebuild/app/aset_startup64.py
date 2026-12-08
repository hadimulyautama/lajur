"""Append-only asset dependency successor; no acceptance of partial installs."""
import hashlib,re
from . import aset_startup63 as prior
VERSION='0064_dependensi_pengakuan_aset'
PRIOR_MIGRATION_SHA='ff89734cd36af0c3c6198e923aa8d46c9412b6ad3348bcb4779fd65a0210aee6'
MIGRATION_SHA='64e298c5e9221dc8a862d9dbe93df42cf9938b48c1ec1cea0125a17864e8c874'
EXPECTED='44c800d11f7800668c22bbe96044f63c269450bca8ba7ff9910434d5581a2364'
SYSTEM_AFTER=prior.SYSTEM_AFTER
CORE_AFTER=prior.CORE_AFTER
PRIOR_BEFORE={'59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e':'8092a285bccb3ad0e80827351194ebacae0f0c9e102eb588ed4cbd4359e16830','f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902':'5201cb906b52626406a9daf2a9e1d8db827bdb46f431cf2fec5bec9590e9b1e5'}
PRIOR_AFTER={'59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e':'356435b7ce9015d2e1c1f79e55d92cdbbd1d6f41881f69a6e051707934fe3bb7','f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902':'8379ffc5015014cfd75d4b9400291bcee11fccb81e62c85e64b2fe53274722fe'}
TABLES=prior.TABLES
FUNCTIONS=prior.FUNCTIONS+('registri_dependensi_aset64',)
CATALOG,n=re.subn(r"p.proname IN\([^)]*\)","p.proname IN("+','.join("'"+x+"'"for x in sorted(FUNCTIONS))+")",prior.CATALOG,count=1)
if n!=1:raise RuntimeError('Asset63 function catalogue differs')
REGISTRY='SELECT lajur.registri_dependensi_aset64()'
PRIOR_REGISTRY_SHA=hashlib.sha256(prior.REGISTRY.encode()).hexdigest()
FOOTPRINT="SELECT EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='registri_dependensi_aset64')"
STARTUP_FOOTPRINT=FOOTPRINT+" OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0064_dependensi_pengakuan_aset')"
def pinned():
 checks=list(prior.catalogue_checks());observed={hashlib.sha256(q.encode()).hexdigest():e for q,p,e in checks}
 return(prior.pinned()and prior.MIGRATION_SHA==PRIOR_MIGRATION_SHA and len(checks)==55 and set(PRIOR_BEFORE)==set(PRIOR_AFTER)
  and all(observed.get(k)==v and type(PRIOR_AFTER[k])is str and re.fullmatch('[0-9a-f]{64}',PRIOR_AFTER[k])for k,v in PRIOR_BEFORE.items())
  and observed.get(PRIOR_REGISTRY_SHA)==prior.MIGRATION_SHA
  and all(type(x)is str and re.fullmatch('[0-9a-f]{64}',x)for x in(MIGRATION_SHA,EXPECTED,SYSTEM_AFTER,CORE_AFTER)))
def installed(c):return c.execute(FOOTPRINT).fetchone()==(True,)
def catalogue_checks():
 for q,p,e in prior.catalogue_checks():
  sha=hashlib.sha256(q.encode()).hexdigest()
  if sha==PRIOR_REGISTRY_SHA:yield REGISTRY,None,MIGRATION_SHA
  else:yield q,p,PRIOR_AFTER.get(sha,e)
 yield CATALOG,None,EXPECTED
def ready(c):return pinned()and installed(c)and all(c.execute(q,p).fetchone()==(e,)for q,p,e in catalogue_checks())
async def async_ready(c):
 if not pinned():return False
 if await(await c.execute(FOOTPRINT)).fetchone()!=(True,):return False
 for q,p,e in catalogue_checks():
  if await(await c.execute(q,p)).fetchone()!=(e,):return False
 return True
def expected_system_catalogue(c):
 present=c.execute(STARTUP_FOOTPRINT).fetchone()
 if present==(False,):return None
 if present!=(True,)or not ready(c):raise ValueError('Metadata dependensi aset belum terverifikasi.')
 return SYSTEM_AFTER
