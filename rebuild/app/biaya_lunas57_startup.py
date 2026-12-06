"""Expense57 capability over the unchanged frozen Sales56 contract.

No connection, permission or feature activation occurs on import. Body/catalogue
pins stay closed until native synthetic evidence is independently reviewed.
Application discovery uses public catalogs; operator startup also detects an
orphan registry marker, without granting application access to migrasi_modul.
"""
from . import penjualan47_gate as prior
from . import penjualan47_startup as prior_frozen

VERSION='0057_biaya_lunas'
MIGRATION_SHA='99262d201def69e4ea532a8e239f344685720f5736520cc9ebe8b5dd31856916'
EXPECTED='08e680973493e6aa398750c347d424614cba5840190f45be66241d0c3e759755'
SYSTEM_AFTER=prior_frozen.SYSTEM_AFTER
WRITER='lajur.ubah_dokumen_biaya(uuid,integer,uuid,text,jsonb,text)'
METADATA='lajur.registri_biaya_lunas57()'
OLD_BODY_SHA='ab70d1841c026c6cdaf2d79ff4a75a902ba860b0042211eea167c73928a4461b'
NEW_BODY_SHA='28afbcac5978b7cf3e9282d722a92114e6b9d46f7490cf86f4bcea2638346300'
REGISTRY='SELECT lajur.registri_biaya_lunas57()'
MARKER_SQL="SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0057_biaya_lunas'"
APP_TEST=("to_regprocedure('lajur.registri_biaya_lunas57()')IS NOT NULL OR EXISTS("
 "SELECT FROM pg_proc p WHERE p.oid=to_regprocedure("
 "'lajur.ubah_dokumen_biaya(uuid,integer,uuid,text,jsonb,text)')"
 "AND encode(sha256(convert_to(p.prosrc,'UTF8')),'hex')<>"
 "'ab70d1841c026c6cdaf2d79ff4a75a902ba860b0042211eea167c73928a4461b')")
FOOTPRINT='SELECT '+APP_TEST
STARTUP_FOOTPRINT=('SELECT ('+APP_TEST+")OR EXISTS(SELECT FROM lajur.migrasi_modul "
 "WHERE versi='0057_biaya_lunas')")
CATALOG="""WITH funcs AS(
 SELECT p.* FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
 WHERE n.nspname='lajur'AND p.proname IN('ubah_dokumen_biaya','registri_biaya_lunas57')),
 body AS(SELECT jsonb_agg(jsonb_build_object(
 'name',p.proname,'args',oidvectortypes(p.proargtypes),
 'arguments',pg_get_function_arguments(p.oid),'returns',format_type(p.prorettype,NULL),
 'owner',pg_get_userbyid(p.proowner),'language',(SELECT lanname FROM pg_language WHERE oid=p.prolang),
 'definer',p.prosecdef,'config',p.proconfig,'body',md5(p.prosrc),
 'strict',p.proisstrict,'volatility',p.provolatile,'parallel',p.proparallel,
 'leakproof',p.proleakproof,'cost',p.procost,'rows',p.prorows,
 'acl',(SELECT jsonb_agg(jsonb_build_array(
 CASE WHEN a.grantee=0 THEN 'PUBLIC'ELSE pg_get_userbyid(a.grantee)END,
 pg_get_userbyid(a.grantor),a.privilege_type,a.is_grantable)
 ORDER BY CASE WHEN a.grantee=0 THEN 'PUBLIC'ELSE pg_get_userbyid(a.grantee)END,
 pg_get_userbyid(a.grantor),a.privilege_type)
 FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a))
 ORDER BY p.proname,oidvectortypes(p.proargtypes))value FROM funcs p)
 SELECT encode(sha256(convert_to(value::text,'UTF8')),'hex')FROM body"""


def _digest(value):
    return(type(value)is str and len(value)==64
           and set(value)<=set('0123456789abcdef')and value!='0'*64)


def pinned():
    return prior.pinned()and all(_digest(v)for v in(
        MIGRATION_SHA,EXPECTED,SYSTEM_AFTER,OLD_BODY_SHA,NEW_BODY_SHA))


def installed(conn):
    return conn.execute(FOOTPRINT).fetchone()==(True,)


def catalogue_checks():
    # Never call prior.ready(): the integrator can make it delegate to57.
    yield from prior.checks()
    yield CATALOG,None,EXPECTED
    yield REGISTRY,None,MIGRATION_SHA


def ready(conn):
    return(pinned()and installed(conn)and all(
        conn.execute(query,params).fetchone()==(expected,)
        for query,params,expected in catalogue_checks()))


async def async_ready(conn):
    if not pinned():
        return False
    row=await conn.execute(FOOTPRINT)
    if await row.fetchone()!=(True,):
        return False
    for query,params,expected in catalogue_checks():
        row=await conn.execute(query,params)
        if await row.fetchone()!=(expected,):
            return False
    return True


def expected_system_catalogue(conn):
    # This startup-only query needs the already-authorized operator reader.
    # It catches marker-only partial installs that public catalogs cannot show.
    footprint=conn.execute(STARTUP_FOOTPRINT).fetchone()
    if footprint==(False,):
        return None
    if footprint!=(True,)or not pinned():
        raise ValueError('Kapabilitas koreksi Biaya lunas57 belum terverifikasi.')
    if conn.execute(MARKER_SQL).fetchone()!=(MIGRATION_SHA,):
        raise ValueError('Registry koreksi Biaya lunas57 tidak sesuai.')
    for query,params,expected in catalogue_checks():
        if conn.execute(query,params).fetchone()!=(expected,):
            raise ValueError('Metadata atau hak koreksi Biaya lunas57 tidak sesuai.')
    return SYSTEM_AFTER
