"""Expense VAT59 successor calibrated on isolated nativePG18.7; historical58 stays frozen."""
import hashlib
from . import biaya_berulang58_startup as prior
VERSION='0059_biaya_berulang_ppn'
MIGRATION_SHA='b79f82daf246f90f5a7c981d2947f3632b0c323781da0861f57e8526a487d9af'
EXPECTED='20cb0a1565efd008510a0ef8b4ebd0a82ce380cf100170532d68e2b7eee04239'
SYSTEM_AFTER='cca06873da73f8f9aabbd2ecd9489b7e4033e610920c9e20c45c4b84610b80e2'
PRIOR_AFTER={'e3d37efb84e3acabd79672b20badce8a5f414bbf40bf068fcec38bd0e9ff57c1': 'f653d52d3ebd2e456f51d9e7e133bf776645b6ada2783f4289337f6ed8b31161'}
EXCLUSIVE_FUNCTIONS=('_item_dasar_biaya_berulang59','_normalisasi_biaya_berulang59',
 '_cek_template_biaya_berulang59','_isian_biaya_berulang59','_bukti_isian_biaya_berulang59',
 '_bukti_item_ppn_biaya_berulang59','_baris_ppn_biaya_berulang59','registri_biaya_berulang59')
BEFORE_BODIES={'lajur.normalisasi_biaya_berulang58(jsonb)': '71bf5f65de735ddb1797dbf2884caf133edf37965b8b3f9e523b782fd22050aa', 'lajur._cek_template_biaya58(uuid,jsonb)': 'e990e63b28f3f636df53f2e362b7d0909acb20361442794274d70250b3e1855b', 'lajur.jalankan_biaya_berulang58(uuid,integer,integer,uuid)': 'b119adf2f3b540a966844bb8b1b2f1381cccf60f78bdeff7b499ee4868003631', 'lajur.jaga_pelaksanaan_biaya_berulang58()': '146dd62960af32c2178713188aecb69cdd07bbb257a5c2fdf31cf822d581a1da', 'lajur.status_biaya_berulang58(uuid)': '3db77e8892dff56dd72be53814eb8fd517f9002e3d0790d9c210de9a9e7691ba'}
FUNCTIONS=tuple(sorted(set(prior.FUNCTIONS)|set(EXCLUSIVE_FUNCTIONS)))
_old="AND p.proname IN("+','.join("'"+x+"'"for x in prior.FUNCTIONS)+"))"
_new="AND p.proname IN("+','.join("'"+x+"'"for x in FUNCTIONS)+"))"
if prior.CATALOG.count(_old)!=1:raise RuntimeError('Frozen58 catalogue shape differs')
CATALOG=prior.CATALOG.replace(_old,_new)
_names=','.join("'"+x+"'"for x in EXCLUSIVE_FUNCTIONS)
_values=','.join("('"+sig+"','"+h+"')"for sig,h in BEFORE_BODIES.items())
# Only existing58 bodies are compared: cold schemas42..57 have none of these
# functions and MUST remain absent, not a partial59 installation.
FOOTPRINT=("SELECT EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace"
 " WHERE n.nspname='lajur'AND p.proname IN("+_names+")) OR EXISTS("
 "SELECT FROM(VALUES"+_values+")expected(signature,hash)JOIN pg_proc p"
 " ON p.oid=to_regprocedure(expected.signature)"
 " WHERE encode(sha256(convert_to(p.prosrc,'UTF8')),'hex')IS DISTINCT FROM expected.hash)")
STARTUP_FOOTPRINT=FOOTPRINT+" OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0059_biaya_berulang_ppn')"
REGISTRY='SELECT lajur.registri_biaya_berulang59()'


def _digest(value):
 return type(value)is str and len(value)==64 and set(value)<=set('0123456789abcdef')and value!='0'*64


def pinned():
 return prior.pinned()and all(_digest(v)for v in(MIGRATION_SHA,EXPECTED,SYSTEM_AFTER))and bool(PRIOR_AFTER)and all(_digest(k)and _digest(v)for k,v in PRIOR_AFTER.items())and all(_digest(v)for v in BEFORE_BODIES.values())


def installed(conn):return conn.execute(FOOTPRINT).fetchone()==(True,)


def catalogue_checks():
 for query,params,expected in prior.catalogue_checks():
  yield query,params,PRIOR_AFTER.get(hashlib.sha256(query.encode()).hexdigest(),expected)
 yield CATALOG,None,EXPECTED
 yield REGISTRY,None,MIGRATION_SHA


def ready(conn):
 return pinned()and installed(conn)and all(conn.execute(q,p).fetchone()==(e,)for q,p,e in catalogue_checks())


async def async_ready(conn):
 if not pinned():return False
 row=await conn.execute(FOOTPRINT)
 if await row.fetchone()!=(True,):return False
 for query,params,expected in catalogue_checks():
  row=await conn.execute(query,params)
  if await row.fetchone()!=(expected,):return False
 return True


def expected_system_catalogue(conn):
 present=conn.execute(STARTUP_FOOTPRINT).fetchone()
 if present==(False,):return None
 if present!=(True,)or not pinned():raise ValueError('PPN Biaya Berulang belum terverifikasi.')
 if conn.execute("SELECT sha256 FROM lajur.migrasi_modul WHERE versi=%s",(VERSION,)).fetchone()!=(MIGRATION_SHA,):raise ValueError('Registry PPN Biaya Berulang tidak sesuai.')
 for query,params,expected in catalogue_checks():
  if conn.execute(query,params).fetchone()!=(expected,):raise ValueError('Metadata atau hak PPN Biaya Berulang tidak sesuai.')
 return SYSTEM_AFTER
