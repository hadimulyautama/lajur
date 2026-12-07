"""Exact VAT purchase60 successor. Uncalibrated candidates fail closed.

Frozen predecessor pins stay intact. Adoption requires nativePG18.7 metadata
and preserved-facts proof. Reader59 cannot be used after migration60.
"""
import hashlib
from . import biaya_berulang59_startup as prior
VERSION='0060_ppn_pembelian'
MIGRATION_SHA='1420b1c54064729cd54fc8878f8e57020ecf833d87664816db60f84704a3e1fb'
EXPECTED='50d864c4e4bade387f41478a32c86d6fb530cd042a755cb915de09172163b3c0'
SYSTEM_AFTER='cca06873da73f8f9aabbd2ecd9489b7e4033e610920c9e20c45c4b84610b80e2'
PRIOR_AFTER={'7e87677d20f5ba6a698362c0129ab7c8a8ce3598b25481640ebd1cfb84ee29df': 'ed34908712a6ccb28ae70070e4cecb6fa4ba1e3e7da6b1aa0a50d4c4561d92bc'}
EXCLUSIVE_FUNCTIONS=('_normalisasi_pembelian60','_akun_masukan_pembelian60','_kunci_pajak_pembelian60','_snapshot_pembelian60','_baris_pembelian60','registri_ppn_pembelian60')
PATCHED_FUNCTIONS=('normalisasi_pembelian_barang','_snapshot_pembelian26','_payload_pembelian26','_catat_pembelian26','simpan_pembelian_barang','simpan_koreksi_pembelian_barang','jaga_pembelian_barang26')
BEFORE_BODIES={'lajur.normalisasi_pembelian_barang(jsonb)': 'a4f8fd9be2f7dcb4efdc6ce47901a64c9aa08856f6766e8829d0a8258c880469', 'lajur._snapshot_pembelian26(uuid,uuid,uuid,date,date,date,text,text,text,jsonb,uuid,bigint)': '83a172bb949a34d47b50dc6ff502fbb82613a9622f4ce5522820eaa038723d38', 'lajur._payload_pembelian26(uuid,text,uuid,uuid,date,date,date,text,text,text,jsonb)': '739749a72477370e3f9a2d826bf8101680ad3a945e2b34ca2e5171e7553a5e82', 'lajur._catat_pembelian26(uuid,uuid,uuid,uuid,uuid,date,date,date,text,text,text,jsonb)': '4d525cc9fe7f875b54fd13cbf7141a3e0f7a4c0aeb8bd4a8c1031d0d6f488780', 'lajur.simpan_pembelian_barang(uuid,uuid,text,uuid,uuid,date,date,date,text,text,text,jsonb)': '76ceee2bd18f258f5bfa2ef4177d18b7c9788e519b84e2b980f5839d73ac5a3b', 'lajur.simpan_koreksi_pembelian_barang(uuid,uuid,uuid,text,text,jsonb)': 'f4d43c7abc9d63718ee51e030c73d10ac39e9011a253ede3819d7366f5f7d925', 'lajur.jaga_pembelian_barang26()': '87324803b27b806259013128443d6d2eb0de501827b8d7c568fe5aee839b0808'}
FUNCTIONS=tuple(sorted(set(prior.FUNCTIONS)|set(EXCLUSIVE_FUNCTIONS)|set(PATCHED_FUNCTIONS)))
_old="AND p.proname IN("+','.join("'"+x+"'"for x in prior.FUNCTIONS)+"))"
_new="AND p.proname IN("+','.join("'"+x+"'"for x in FUNCTIONS)+"))"
if prior.CATALOG.count(_old)!=1:raise RuntimeError('Frozen59 catalogue shape differs')
CATALOG=prior.CATALOG.replace(_old,_new)
_names=','.join("'"+x+"'"for x in EXCLUSIVE_FUNCTIONS)
_values=','.join("('"+sig+"','"+h+"')"for sig,h in BEFORE_BODIES.items())
FOOTPRINT=("SELECT EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname IN("+_names+"))OR EXISTS(SELECT FROM(VALUES"+_values+")expected(signature,hash)JOIN pg_proc p ON p.oid=to_regprocedure(expected.signature)WHERE encode(sha256(convert_to(p.prosrc,'UTF8')),'hex')IS DISTINCT FROM expected.hash)")
STARTUP_FOOTPRINT=FOOTPRINT+" OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0060_ppn_pembelian')"
REGISTRY='SELECT lajur.registri_ppn_pembelian60()'
def _digest(v):return type(v)is str and len(v)==64 and set(v)<=set('0123456789abcdef')and v!='0'*64
def pinned():return prior.pinned()and all(_digest(v)for v in(MIGRATION_SHA,EXPECTED,SYSTEM_AFTER))and bool(BEFORE_BODIES)and all(_digest(v)for v in BEFORE_BODIES.values())and all(_digest(k)and _digest(v)for k,v in PRIOR_AFTER.items())
def installed(conn):return conn.execute(FOOTPRINT).fetchone()==(True,)
def catalogue_checks():
 for q,p,e in prior.catalogue_checks():yield q,p,PRIOR_AFTER.get(hashlib.sha256(q.encode()).hexdigest(),e)
 yield CATALOG,None,EXPECTED
 yield REGISTRY,None,MIGRATION_SHA
def ready(conn):return pinned()and installed(conn)and all(conn.execute(q,p).fetchone()==(e,)for q,p,e in catalogue_checks())
async def async_ready(conn):
 if not pinned():return False
 row=await conn.execute(FOOTPRINT)
 if await row.fetchone()!=(True,):return False
 for q,p,e in catalogue_checks():
  row=await conn.execute(q,p)
  if await row.fetchone()!=(e,):return False
 return True
def expected_system_catalogue(conn):
 present=conn.execute(STARTUP_FOOTPRINT).fetchone()
 if present==(False,):return None
 if present!=(True,)or not pinned():raise ValueError('PPN Tagihan Pembelian belum terverifikasi.')
 if conn.execute("SELECT sha256 FROM lajur.migrasi_modul WHERE versi=%s",(VERSION,)).fetchone()!=(MIGRATION_SHA,):raise ValueError('Registry PPN Tagihan Pembelian tidak sesuai.')
 for q,p,e in catalogue_checks():
  if conn.execute(q,p).fetchone()!=(e,):raise ValueError('Metadata atau hak PPN Tagihan Pembelian tidak sesuai.')
 return SYSTEM_AFTER
