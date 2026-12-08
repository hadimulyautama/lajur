"""Exact commercial-procurement67 successor; uncalibrated metadata fails closed."""
import hashlib,re
from . import aset_startup66 as prior
VERSION='0067_pengadaan_barang_komersial'
PRIOR_MIGRATION_SHA='80a64a5e09d6597234c2088cc6670d51caf06e67cb75cdfe37f4d4aeef36ebba'
# Assigned only from root's native calibration, never inferred from live data.
MIGRATION_SHA='7cd342ac6a1b841d76ab4f4663e04669e3c94696ca168d943ce047929455e103'
EXPECTED='74103178bd7e1f7dcf6a8a0d13466b1aff3134ff97510f0bffaea2853293b835'
SYSTEM_AFTER='283e62ef07ae1ddf53a16501c8379a3191ea83c18456f227bf6ac70a10d71d7c'
CORE_AFTER=prior.CORE_AFTER
PRIOR_BEFORE={'7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': 'ffe5eac267be09370fdb3f670b37acdf5de164e21cb54d7a1aaaf8f17cf44b93', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': 'da3efdeb3ac72ed69bc700200651389b45c7a36e35d537af5e3821b186c05e06'}
PRIOR_AFTER={'7215a4ed6fff05a5ddb3c431af597cbad87472123c3184c8b835aa5e3bd3967c': 'f813286a8ef675d9a0c30896241be3deb5661be79ccddc307af9564c813c6290', '6ec5ce3b3b5ff31fb0885ba8e33a7af200e84a4d2c0cb2a1a1a21b8621b59c2c': 'd090e41b706b25a2c039fed8d8df4a43f7d6115a16e1c9b4c00254dc7dd63b7a'}
TABLES=prior.TABLES
CHANGED_FUNCTIONS=(
 '_isian_dokumen_pembelian65','_snapshot_dokumen_pembelian65','simpan_dokumen_pembelian65','jaga_dokumen_pembelian65',
 '_pajak_item_pembelian66','simpan_penerimaan_pembelian65','_snapshot_keuangan_pembelian65','simpan_keuangan_pembelian65',
 '_snapshot_uang_muka_pengadaan65','_simpan_uang_muka_pengadaan65','_pembayaran_grup_pembelian65','_sumber_tagihan_pembelian65')
NEW_FUNCTIONS=(
 '_ppn_angka67','_isian_barang_pengadaan67','_snapshot_barang_pengadaan67','_kunci_barang_pengadaan67',
 '_tujuan_dokumen_pengadaan67','pratinjau_dokumen_pengadaan67','registri_pengadaan67')
FUNCTIONS=tuple(dict.fromkeys(prior.FUNCTIONS+CHANGED_FUNCTIONS+NEW_FUNCTIONS))
CATALOG,n=re.subn(r'p.proname IN\([^)]*\)',"p.proname IN("+','.join("'"+x+"'"for x in sorted(FUNCTIONS))+")",prior.CATALOG,count=1)
if n!=1:raise RuntimeError('Prior66 function catalogue differs')
REGISTRY='SELECT lajur.registri_pengadaan67()'
PRIOR_REGISTRY_SHA=hashlib.sha256(prior.REGISTRY.encode()).hexdigest()
FOOTPRINT="SELECT EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname IN("+','.join("'"+x+"'"for x in NEW_FUNCTIONS)+"))"
STARTUP_FOOTPRINT=FOOTPRINT+" OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0067_pengadaan_barang_komersial')"

def digest(v):return type(v)is str and re.fullmatch('[0-9a-f]{64}',v)is not None

def pinned():
 if not(prior.pinned()and prior.MIGRATION_SHA==PRIOR_MIGRATION_SHA
  and all(digest(v)for v in(MIGRATION_SHA,EXPECTED,SYSTEM_AFTER,CORE_AFTER))
  and type(PRIOR_BEFORE)is dict and type(PRIOR_AFTER)is dict
  and bool(PRIOR_AFTER)and set(PRIOR_BEFORE)==set(PRIOR_AFTER)):return False
 checks=list(prior.catalogue_checks())
 observed={hashlib.sha256(q.encode()).hexdigest():e for q,p,e in checks}
 return(len(observed)==len(checks)and PRIOR_REGISTRY_SHA not in PRIOR_BEFORE
  and all(digest(k)and k in observed and observed[k]==v and digest(PRIOR_AFTER[k])for k,v in PRIOR_BEFORE.items())
  and observed.get(PRIOR_REGISTRY_SHA)==prior.MIGRATION_SHA)

def installed(c):return c.execute(FOOTPRINT).fetchone()==(True,)

def catalogue_checks():
 # Enumeration remains available for root's source-only calibration tooling.
 # Readiness never executes these expectations before pinned() passes.
 replacements=PRIOR_AFTER if type(PRIOR_AFTER)is dict else{}
 for q,p,e in prior.catalogue_checks():
  key=hashlib.sha256(q.encode()).hexdigest()
  if key==PRIOR_REGISTRY_SHA:yield REGISTRY,None,MIGRATION_SHA
  else:yield q,p,replacements.get(key,e)
 yield CATALOG,None,EXPECTED

def ready(c):
 return pinned()and installed(c)and all(c.execute(q,p).fetchone()==(e,)for q,p,e in catalogue_checks())

async def async_ready(c):
 if not pinned()or await(await c.execute(FOOTPRINT)).fetchone()!=(True,):return False
 for q,p,e in catalogue_checks():
  if await(await c.execute(q,p)).fetchone()!=(e,):return False
 return True

def expected_system_catalogue(c):
 present=c.execute(STARTUP_FOOTPRINT).fetchone()
 if present==(False,):return None
 if present!=(True,)or not ready(c):raise ValueError('Metadata Pengadaan Barang belum terverifikasi.')
 return SYSTEM_AFTER
