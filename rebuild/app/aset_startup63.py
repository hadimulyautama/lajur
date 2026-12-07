"""Successor metadata for company-owned automatic asset depreciation.

Fail closed until independent native catalogue review supplies exact pins.
The complete predecessor chain is proved by the successor registry RPC.
"""
import hashlib,re
from . import aset_startup62 as prior
VERSION='0063_otomasi_aset'
MIGRATION_SHA=None
EXPECTED=None
SYSTEM_AFTER=None
CORE_AFTER=None
PRIOR_BEFORE={}
PRIOR_AFTER={}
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
