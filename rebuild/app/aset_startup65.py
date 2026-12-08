"""Exact successor for the unified asset-purchase workflow. Unpinned is fail-closed."""
import hashlib,re
from . import aset_startup64 as prior
VERSION='0065_pembelian_aset_berunit'
PRIOR_MIGRATION_SHA=prior.MIGRATION_SHA
MIGRATION_SHA='aeba7ec71962376dd95b37dd13c68182683491e860e54f498ad2a87d77988a01'
EXPECTED='7709a721aa0702593e701752da3d1d0ead1704545d84b8bef59c19514e26d565'
SYSTEM_AFTER='283e62ef07ae1ddf53a16501c8379a3191ea83c18456f227bf6ac70a10d71d7c'
CORE_AFTER=prior.CORE_AFTER
PRIOR_BEFORE={'85a4ff64be8c87b08363ce385febefbee502cede66a768eda9072a85e3256369': 'f86898836d33551f7773b4bc296d8b604bfece256b689da8380994f103e6fa3a', '7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '9a33107733a73232098ac6095176d6ce6f06d386a048c6d480f7d50fbc5a1ded', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '1b4c32d09275ecc9bdd203c31250663eaa4a88f4c27cfa029c21b53370cab726', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': '356435b7ce9015d2e1c1f79e55d92cdbbd1d6f41881f69a6e051707934fe3bb7', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': '8379ffc5015014cfd75d4b9400291bcee11fccb81e62c85e64b2fe53274722fe', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': '44c800d11f7800668c22bbe96044f63c269450bca8ba7ff9910434d5581a2364'}
PRIOR_AFTER={'85a4ff64be8c87b08363ce385febefbee502cede66a768eda9072a85e3256369': '305dd0b77ce8b37391cd5c910b8e50244da3a2221fbd04e2d7840c9e43e1ed3e', '7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': '4f79b8d4296297724f8e78a7ca954005d0a4ed085ef6f0d514c02c5ee0712eb6', '8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '283e62ef07ae1ddf53a16501c8379a3191ea83c18456f227bf6ac70a10d71d7c', '59af69d6d6522dc84c36cf3b8c8dba97252d9105c65a68a0f87b06436042746e': 'd1fb6228032d6edd49a7b36465654932dc3113f10b89383fec33df2df2c7513a', 'f3c94979e1f51848d810200740bbd83cac0d764a6befa378dee5a695ab477902': 'c38ac86687e7394226bb21b587ee884754b53f17aca5e75d4b3978d9ad65d769', 'fe778ac15662be7b98d79a3f620279998615e7471af8db104a455e86df990b40': 'bccc2de8d2822f90899e5ed6776b609c5a448d7264117cca12f08d2051efe6c1'}
TABLES=prior.TABLES+('nomor_dokumen_pembelian65','dokumen_pembelian65','versi_dokumen_pembelian65','item_dokumen_pembelian65','asal_pesanan_pembelian65',
 'penerimaan_pembelian65','unit_penerimaan_pembelian65','invoice_pembelian_aset65','peristiwa_pembelian_aset65','identitas_unit_pembelian65','pengakuan_unit_pembelian65','konteks_pembelian_anak65','tagihan_pembelian65','pembayaran_pembelian')
FUNCTIONS=prior.FUNCTIONS+('_isian_dokumen_pembelian65','_snapshot_dokumen_pembelian65','simpan_dokumen_pembelian65','jaga_dokumen_pembelian65',
 'simpan_penerimaan_pembelian65','_kunci_invoice_aset65','jaga_invoice_aset65','_saldo_pembelian_aset65','_snapshot_keuangan_pembelian65','pratinjau_keuangan_pembelian65',
 '_kunci_anak_pembelian65','simpan_keuangan_pembelian65','registri_pembelian_aset65','jaga_konteks_pembelian65','daftarkan_tagihan_pembelian65','_saldo_pembayaran_pembelian65','_sumber_tagihan_pembelian65','_kunci_sumber_tagihan_pembelian65','_pembayaran_grup_pembelian65','_kejadian_pengadaan65','_saldo_pengadaan65','_snapshot_uang_muka_pengadaan65','_simpan_uang_muka_pengadaan65','_snapshot_pembayaran27','_simpan_pembayaran27','jaga_pembayaran_pembelian27','posisi_utang_aset65','saldo_pengadaan65')
CATALOG,n=re.subn(r"c.relname IN\([^)]*\)","c.relname IN("+','.join("'"+x+"'"for x in sorted(TABLES))+")",prior.CATALOG,count=1)
if n!=1:raise RuntimeError('Asset64 table catalogue differs')
CATALOG,n=re.subn(r"p.proname IN\([^)]*\)","p.proname IN("+','.join("'"+x+"'"for x in sorted(FUNCTIONS))+")",CATALOG,count=1)
if n!=1:raise RuntimeError('Asset64 function catalogue differs')
REGISTRY='SELECT lajur.registri_pembelian_aset65()'
PRIOR_REGISTRY_SHA=hashlib.sha256(prior.REGISTRY.encode()).hexdigest()
FOOTPRINT="SELECT EXISTS(SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname IN("+','.join("'"+x+"'"for x in TABLES[len(prior.TABLES):]if x.endswith('65'))+") ) OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='registri_pembelian_aset65')"
STARTUP_FOOTPRINT=FOOTPRINT+" OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0065_pembelian_aset_berunit')"
def digest(x):return type(x)is str and re.fullmatch('[0-9a-f]{64}',x)is not None

def pinned():
 checks=list(prior.catalogue_checks());observed={hashlib.sha256(q.encode()).hexdigest():e for q,p,e in checks}
 return(prior.pinned()and prior.MIGRATION_SHA==PRIOR_MIGRATION_SHA and len(checks)==56 and bool(PRIOR_AFTER)and set(PRIOR_BEFORE)==set(PRIOR_AFTER)
  and all(observed.get(k)==v and digest(PRIOR_AFTER[k])for k,v in PRIOR_BEFORE.items())
  and observed.get(PRIOR_REGISTRY_SHA)==prior.MIGRATION_SHA and all(digest(x)for x in(MIGRATION_SHA,EXPECTED,SYSTEM_AFTER,CORE_AFTER)))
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
 if present!=(True,)or not ready(c):raise ValueError('Metadata Pembelian Aset belum terverifikasi.')
 return SYSTEM_AFTER
