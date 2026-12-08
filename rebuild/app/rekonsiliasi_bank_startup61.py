"""Exact61 reader over frozen60, usable by identity and tenant principals.

Only public pg_catalog and the narrowly scoped metadata RPC are queried. Reader
readiness is independent of the matching write switch; no QA factory is used.
Native source proof: kas-bank60/lifecycle-contract.json, SQL bae44521….
"""
import hashlib
import re
from . import pembelian_ppn60_startup as prior

VERSION='0061_rekonsiliasi_bank_manual'
MIGRATION_SHA='bae445211c261105015615ede952592bbf7348a3522bb4080f3aef661fbe3a53'
EXPECTED='7386c47ff58a6c0c4fabf8ac2bb0a2fb1531fdd0ee635b049ac2647487802784'
SYSTEM_AFTER='99c3108b6bbc576f8a4edb0011cb2b598b4c7100ab572bf70f7d13c07ca12766'
CORE_AFTER='d44d965cbaaadc1cf052131df3ec4e1445ee33a317a646f127698a3ece48a587'
PRIOR_AFTER={'8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f':SYSTEM_AFTER}
TABLES=('kas_bank_revisi','kas_bank_baris_bank','kas_bank_cocok','kas_bank_peristiwa','kas_bank_alokasi','kas_bank_permintaan','kas_bank_nomor','kas_bank_bukti_peristiwa')
FUNCTIONS=('kas_bank_jaga_induk7','_kas_bank_periode7','_kas_bank_mulai7','_kas_bank_selesai7','kas_bank_manual7','kas_bank_cocok7','kas_bank_batal7','registri_rekonsiliasi_bank61','_kas_bank_nomor7','_kas_bank_tulis_bukti7','kas_bank_bukti_ubah7')
# Reuse the frozen metadata shape, changing only the reviewed61 object scope.
CATALOG,n=re.subn(r"c.relname IN\([^)]*\)","c.relname IN("+','.join("'"+x+"'"for x in TABLES)+")",prior.CATALOG,count=1)
if n!=1:raise RuntimeError('Frozen60 relation catalogue differs')
CATALOG,n=re.subn(r"p.proname IN\([^)]*\)","p.proname IN("+','.join("'"+x+"'"for x in FUNCTIONS)+")",CATALOG,count=1)
if n!=1:raise RuntimeError('Frozen60 function catalogue differs')
REGISTRY='SELECT lajur.registri_rekonsiliasi_bank61()'
GUARD="""SELECT coalesce(count(*)=1 AND bool_and(
 t.tgfoid=to_regprocedure('lajur.kas_bank_jaga_induk7()')AND t.tgname='kas_bank_jaga_induk7'
 AND t.tgtype=23 AND t.tgenabled='O'AND NOT t.tgisinternal AND NOT t.tgdeferrable AND NOT t.tginitdeferred
 AND t.tgattr::text=''AND t.tgargs=''::bytea AND t.tgqual IS NULL AND t.tgconstraint=0
 AND t.tgconstrrelid=0 AND t.tgconstrindid=0 AND t.tgparentid=0 AND t.tgoldtable IS NULL AND t.tgnewtable IS NULL),false)
 FROM pg_trigger t WHERE t.tgrelid=to_regclass('lajur.rekening')
 AND(t.tgname='kas_bank_jaga_induk7'OR t.tgfoid=to_regprocedure('lajur.kas_bank_jaga_induk7()'))"""

# Any partial footprint must be rejected even when the write flag is off.
FOOTPRINT="SELECT EXISTS(SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname LIKE 'kas_bank_%')OR EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND(p.proname LIKE '%kas_bank%'OR p.proname='registri_rekonsiliasi_bank61'))OR EXISTS(SELECT FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND t.tgname='kas_bank_jaga_induk7')"
STARTUP_FOOTPRINT=FOOTPRINT+" OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='0061_rekonsiliasi_bank_manual')"


def _digest(value):return prior._digest(value)


def pinned():
    checks=list(prior.catalogue_checks())
    changed=[expected for q,_,expected in checks if hashlib.sha256(q.encode()).hexdigest()in PRIOR_AFTER]
    return(prior.pinned()and all(_digest(v)for v in(MIGRATION_SHA,EXPECTED,SYSTEM_AFTER,CORE_AFTER))
        and len(checks)==49 and changed==[prior.SYSTEM_AFTER])


def installed(conn):return conn.execute(FOOTPRINT).fetchone()==(True,)


def catalogue_checks():
    for q,p,e in prior.catalogue_checks():yield q,p,PRIOR_AFTER.get(hashlib.sha256(q.encode()).hexdigest(),e)
    yield CATALOG,None,EXPECTED
    yield GUARD,None,True
    # The RPC verifies the exact complete predecessor registry, not only own row.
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
    if present!=(True,)or not ready(conn):raise ValueError('Metadata Rekonsiliasi bank belum terverifikasi.')
    return SYSTEM_AFTER
