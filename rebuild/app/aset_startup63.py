"""Successor metadata for company-owned automatic asset depreciation.

Fail closed until independent native catalogue review supplies exact pins.
The complete predecessor chain is proved by the successor registry RPC.
"""
import hashlib,re
from . import aset_startup62 as prior
VERSION='0063_otomasi_aset'
MIGRATION_SHA='ff89734cd36af0c3c6198e923aa8d46c9412b6ad3348bcb4779fd65a0210aee6'
EXPECTED='5201cb906b52626406a9daf2a9e1d8db827bdb46f431cf2fec5bec9590e9b1e5'
SYSTEM_AFTER='1b4c32d09275ecc9bdd203c31250663eaa4a88f4c27cfa029c21b53370cab726'
CORE_AFTER='d44d965cbaaadc1cf052131df3ec4e1445ee33a317a646f127698a3ece48a587'
PRIOR_BEFORE={'8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '6b085f586e0e021bacb6462f6a71c55c5f3976c35f717b2da96d35911bc2f3c9', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': '3745e1e8ef7cc3c1df7c4f861c300b2b7a2cca4bf6347832053688d4edbb8792'}
PRIOR_AFTER={'8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '1b4c32d09275ecc9bdd203c31250663eaa4a88f4c27cfa029c21b53370cab726', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': '8092a285bccb3ad0e80827351194ebacae0f0c9e102eb588ed4cbd4359e16830'}
TABLES=prior.TABLES+('jadwal_susut63','pelaksanaan_susut63','kesehatan_aset63')
FUNCTIONS=prior.FUNCTIONS+('_konteks_susut63','tanggal_susut63','_identitas_susut63','registri_otomasi_aset63','_hasil_susut63','jalankan_susut_aset62','aset_susut_jatuh_tempo62','status_susut_aset63','catat_kesehatan_aset62')
CATALOG,n=re.subn(r"c.relname IN\([^)]*\)","c.relname IN("+','.join("'"+x+"'"for x in sorted(TABLES))+")",prior.CATALOG,count=1)
if n!=1:raise RuntimeError('Asset62 relation catalogue differs')
CATALOG,n=re.subn(r"p.proname IN\([^)]*\)","p.proname IN("+','.join("'"+x+"'"for x in sorted(FUNCTIONS))+")",CATALOG,count=1)
if n!=1:raise RuntimeError('Asset62 function catalogue differs')
REGISTRY='SELECT lajur.registri_otomasi_aset63()'
PRIOR_REGISTRY_SHA=hashlib.sha256(prior.REGISTRY.encode()).hexdigest()
FOOTPRINT="SELECT EXISTS(SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname IN('jadwal_susut63','pelaksanaan_susut63','kesehatan_aset63'))OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname IN('registri_otomasi_aset63','jalankan_susut_aset62','aset_susut_jatuh_tempo62'))"
STARTUP_FOOTPRINT=FOOTPRINT+" OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0063_otomasi_aset')"
def pinned():
 if not prior.pinned()or not all(prior.prior._digest(x)for x in(MIGRATION_SHA,EXPECTED,SYSTEM_AFTER,CORE_AFTER)):return False
 checks=list(prior.catalogue_checks());observed={hashlib.sha256(q.encode()).hexdigest():e for q,p,e in checks}
 return(len(checks)==54 and set(PRIOR_BEFORE)==set(PRIOR_AFTER)and bool(PRIOR_AFTER)
  and all(observed.get(k)==v and prior.prior._digest(k)and prior.prior._digest(v)and prior.prior._digest(PRIOR_AFTER[k])for k,v in PRIOR_BEFORE.items())
  and observed.get(PRIOR_REGISTRY_SHA)==prior.MIGRATION_SHA)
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
 row=await c.execute(FOOTPRINT)
 if await row.fetchone()!=(True,):return False
 for q,p,e in catalogue_checks():
  row=await c.execute(q,p)
  if await row.fetchone()!=(e,):return False
 return True
def expected_system_catalogue(c):
 present=c.execute(STARTUP_FOOTPRINT).fetchone()
 if present==(False,):return None
 if present!=(True,)or not ready(c):raise ValueError('Metadata otomasi aset belum terverifikasi.')
 return SYSTEM_AFTER
