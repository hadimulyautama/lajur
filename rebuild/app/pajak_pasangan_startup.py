"""Strict private-fixture successor contract; not a numbered/hosted migration.
Old74 pins/checks stay intact. The integrator must seal an assigned release
contract before any hosted installation; this draft refuses Railway context.
"""
import hashlib,os,re
from pathlib import Path
from .static_proof import once
from . import financial_startup74 as prior,otomasi_perusahaan_startup41 as system
VERSION='0075_ppn_pasangan'
SCHEMA_SHA='7e454498852583e8429c052f7eccbd07b3df622e6d8e6e94c2f68ce40bf2b0c5'
EXPECTED='13240bb86ab8bc9f78aa0cfdc9b72ad29f79fa5486f62346c962b00ea3e09473'
BEFORE={'8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '1c04cca64b7d23489f222731cf4ac2ff02f3ad4b3ec37d71c9bd789d9d07b436', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': '6e3771e8cbcb96d3f84393063476a2374f2e9fa2ccd16ebf9742f1b0c1f1a1d6', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': '8e06248c0edb814f5212bb23f7b607e0e5c1b95bfc0ab3de07e39f3b01cef732', '7bc91294e3be9d771efd3434d7a588958bafd031fed2721aa37a4d17f2bc025a': '522d1a219bed89845bea8c4e437b50356bbfb79722fd1002604bb096ca643b07', '4f34011ebbf2298e91ef175945c24b9f13066b9d7df88dfa92701360eccf389e': '3c81d0782cb228d222b6812f83000fcb824d2da5d67f03b54d2ddb1f951b30f0', '99f071cd4b7517921606fb0cc0086b3081e85d8c43330b91731f8a7cbe306586': '956f7f1dfa6e037025aa10d1dde553df9d316421767d182c5cd75738754661c1', 'd1b58c1a07a5e53f59781b53bfde2682251abc9a35f343861ba0053a11065d7e': 'f859b4b1383878851d7637477b5bf60c1b35284cea1c9c45b58ef6f0b0e2ca47', '15e49e4d7dbab44f98ddc286534c2c00a590cdb63a788250b117634604f25bdc': '4fe185ba07ffce79d51cb12cd0fc58de78969155ad33566388b57e897f51de5a'}
AFTER={'8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f': '61bb9c076ddd924f53b2c4fe0e95e640a7d6858353344dc4d7241913197060fe', '46c9a01fad4792768da3e1b4d80bb86be25a850a1c564961c48391c27f7e585e': '10e3812e9e9c98e9af411a49b55eaacfbf28873c65113fc2a1fb8bb03ad35d51', '51701f0bc8b95d0405a6a6a3f4d6188bf4ed94afedd85de237304c7555243477': '179e0dc2b6c24b27fa8a19633464d62a716ed94cae9f8b4c232d163b54e17a06', '7bc91294e3be9d771efd3434d7a588958bafd031fed2721aa37a4d17f2bc025a': '52dd49d7b7a6dc2877b6ac6acfa7922c4816a2b9bb122728825fa1aee73efa6d', '4f34011ebbf2298e91ef175945c24b9f13066b9d7df88dfa92701360eccf389e': '312bd3be8c1af8e0a42a0bfd36efeee2d05c80a64153d4a0fd21588b0211751d', '99f071cd4b7517921606fb0cc0086b3081e85d8c43330b91731f8a7cbe306586': '6dccaff5dbb907f666a0ea87566a19d45e64595437a099aae69c60c8a7b22911', 'd1b58c1a07a5e53f59781b53bfde2682251abc9a35f343861ba0053a11065d7e': 'a557cfbc92ef36051c7fdc0921da9df92f3523d21c3f6938d456738dad394c8c', '15e49e4d7dbab44f98ddc286534c2c00a590cdb63a788250b117634604f25bdc': '21c03172647e17fecad6a2d79f36bb5cb6c33d0d69fb3fdcbbf543ea64b660c2'}
SYSTEM_QUERY_SHA='8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f'
SYSTEM_AFTER=AFTER[SYSTEM_QUERY_SHA]

CATALOG=r"""WITH rels AS(SELECT c.* FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname IN('pajak_pasangan','versi_pajak_pasangan')),
 funcs AS(SELECT p.* FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.simpan_pajak_pasangan(uuid,uuid,uuid,uuid,uuid,uuid,integer,text,text,date,date,numeric,text,text,text,text,boolean)')),
 body AS(SELECT jsonb_build_object(
 'relations',(SELECT jsonb_agg(jsonb_build_object('name',r.relname,'owner',pg_get_userbyid(r.relowner),'kind',r.relkind,'rls',r.relrowsecurity,'force',r.relforcerowsecurity,
 'columns',(SELECT jsonb_agg(jsonb_build_array(a.attnum,a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull,pg_get_expr(d.adbin,d.adrelid),a.attidentity,a.attgenerated)ORDER BY a.attnum)FROM pg_attribute a LEFT JOIN pg_attrdef d ON(d.adrelid,d.adnum)=(a.attrelid,a.attnum)WHERE a.attrelid=r.oid AND a.attnum>0 AND NOT a.attisdropped),
 'constraints',(SELECT jsonb_agg(jsonb_build_array(k.conname,k.contype,pg_get_constraintdef(k.oid),k.condeferrable,k.condeferred,k.convalidated)ORDER BY k.conname)FROM pg_constraint k WHERE k.conrelid=r.oid),
 'indexes',(SELECT jsonb_agg(pg_get_indexdef(i.indexrelid)ORDER BY pg_get_indexdef(i.indexrelid))FROM pg_index i WHERE i.indrelid=r.oid),
 'acl',(SELECT jsonb_agg(jsonb_build_array(CASE WHEN a.grantee=0 THEN'PUBLIC'ELSE pg_get_userbyid(a.grantee)END,a.privilege_type,a.is_grantable)ORDER BY a.grantee::regrole::text,a.privilege_type)FROM aclexplode(coalesce(r.relacl,acldefault('r',r.relowner)))a),
 'policies',(SELECT jsonb_agg(jsonb_build_array(p.polname,p.polcmd,p.polpermissive,(SELECT jsonb_agg(CASE WHEN x=0 THEN'PUBLIC'ELSE pg_get_userbyid(x)END ORDER BY x::regrole::text)FROM unnest(p.polroles)x),pg_get_expr(p.polqual,p.polrelid),pg_get_expr(p.polwithcheck,p.polrelid))ORDER BY p.polname)FROM pg_policy p WHERE p.polrelid=r.oid),
 'triggers',(SELECT jsonb_agg(pg_get_triggerdef(t.oid)ORDER BY t.tgname)FROM pg_trigger t WHERE t.tgrelid=r.oid AND NOT t.tgisinternal))ORDER BY r.relname)FROM rels r),
 'functions',(SELECT jsonb_agg(jsonb_build_object('name',p.oid::regprocedure::text,'owner',pg_get_userbyid(p.proowner),'definition',pg_get_functiondef(p.oid),'acl',(SELECT jsonb_agg(jsonb_build_array(CASE WHEN a.grantee=0 THEN'PUBLIC'ELSE pg_get_userbyid(a.grantee)END,a.privilege_type,a.is_grantable)ORDER BY a.grantee::regrole::text,a.privilege_type)FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a))ORDER BY p.oid::regprocedure::text)FROM funcs p)
 )AS value)
 SELECT encode(sha256(convert_to(value::text,'UTF8')),'hex')FROM body"""
FOOTPRINT="SELECT to_regclass('lajur.pajak_pasangan')IS NOT NULL OR to_regclass('lajur.versi_pajak_pasangan')IS NOT NULL OR to_regprocedure('lajur.simpan_pajak_pasangan(uuid,uuid,uuid,uuid,uuid,uuid,integer,text,text,date,date,numeric,text,text,text,text,boolean)')IS NOT NULL"
# Canonical SECURITY DEFINER registry rejects any unknown entry; staff has no raw registry SELECT.
REGISTRY="SELECT lajur.registri_inti_keuangan74()='71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206'"

RELEASE_SEALED=True # native75 run48981545473; exact source/reader gate remains mandatory
def fixture_enabled():
    # Compatibility name: UI/writer enable is separate from schema readiness.
    return ((RELEASE_SEALED and os.environ.get('LAJUR_PPN_PASANGAN_ENABLED')=='1')
            or(os.environ.get('LAJUR_PPN_PASANGAN_FIXTURE')=='1'and not any(k.startswith('RAILWAY_')for k in os.environ)))
def schema_enabled():
    return RELEASE_SEALED or(os.environ.get('LAJUR_PPN_PASANGAN_FIXTURE')=='1'and not any(k.startswith('RAILWAY_')for k in os.environ))

@once
def pinned():
    checks={hashlib.sha256(q.encode()).hexdigest():e for q,p,e in prior.catalogue_checks()}
    digest=lambda x:type(x)is str and re.fullmatch('[0-9a-f]{64}',x)is not None
    source=Path(__file__).resolve().parent/'pajak_pasangan_schema.sql'
    try:source_ok=hashlib.sha256(source.read_bytes()).hexdigest()==SCHEMA_SHA
    except OSError:source_ok=False
    return (hashlib.sha256(system.CATALOG.encode()).hexdigest()==SYSTEM_QUERY_SHA
            and BEFORE.get(SYSTEM_QUERY_SHA)==prior.SYSTEM_AFTER
            and SYSTEM_AFTER==AFTER.get(SYSTEM_QUERY_SHA))and source_ok and prior.pinned()and digest(SCHEMA_SHA)and digest(EXPECTED)and bool(BEFORE)and set(BEFORE)==set(AFTER)and all(checks.get(k)==v and digest(k)and digest(v)and digest(AFTER[k])for k,v in BEFORE.items())
def present(conn):return prior._presence(conn.execute(FOOTPRINT).fetchone())
def catalogue_checks():
    for q,p,e in prior.catalogue_checks():yield q,p,AFTER.get(hashlib.sha256(q.encode()).hexdigest(),e)
    yield REGISTRY,None,True
    yield CATALOG,None,EXPECTED

def ready(conn):
    if not schema_enabled()or not pinned():return False
    from . import next110_startup as successor
    if successor.present(conn):return successor.ready(conn)
    return schema_enabled()and pinned()and present(conn)and all(prior._matches(conn.execute(q,p).fetchone(),e)for q,p,e in catalogue_checks())
async def async_present(conn):return prior._presence(await(await conn.execute(FOOTPRINT)).fetchone())
async def async_ready(conn):
    if not schema_enabled()or not pinned():return False
    from . import next110_startup as successor
    if await successor.async_present(conn):return await successor.async_ready(conn)
    if not schema_enabled()or not pinned()or not await async_present(conn):return False
    for q,p,e in catalogue_checks():
        if not prior._matches(await(await conn.execute(q,p)).fetchone(),e):return False
    return True


def feature_ready(conn):
    # Keep the reviewed narrow feature check; complete schema checks belong to
    # startup/health/worker preflight, not every caption/account request.
    if not fixture_enabled()or not pinned():return False
    from . import next110_startup as successor
    if successor.present(conn):return successor.feature_ready(conn)
    return fixture_enabled()and pinned()and present(conn)and conn.execute(REGISTRY).fetchone()==(True,)and conn.execute(CATALOG).fetchone()==(EXPECTED,)


def expected_system_catalogue(conn):
    """Pinned successor System seal after complete metadata validation.

    The release flag controls catalogue editing, independently of schema acceptance.
    """
    if not schema_enabled()or not pinned():raise ValueError('Metadata pasangan PPN belum terverifikasi lengkap.')
    from . import next110_startup as successor
    if successor.present(conn):return successor.expected_system_catalogue(conn)
    if not ready(conn):raise ValueError('Metadata pasangan PPN belum terverifikasi lengkap.')
    return SYSTEM_AFTER
