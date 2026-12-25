"""Reuse only pinned catalogue hashes behind an exact live catalogue fingerprint.

No business rows, registry rows, permission/session decisions, tenant bindings
or ready booleans are cached. The fingerprint names every physical row version
of each system catalogue the hashes are derived from, so any DDL, grant, policy,
trigger or role change selects a different entry and the complete original
validation runs again. Ordinary business writes do not disturb it.
"""
import os,re,threading,time
from collections import OrderedDict
from functools import lru_cache
from psycopg.pq import TransactionStatus
from .health_catalogue import _key

# A changed catalogue row always has another (ctid,xmin). pg_roles has no row
# version available to tenant roles, so its readable values are used instead.
CATALOGUES=('pg_class','pg_attribute','pg_attrdef','pg_constraint','pg_index','pg_policy','pg_trigger','pg_proc',
            'pg_type','pg_namespace','pg_collation','pg_language','pg_operator','pg_opclass','pg_rewrite','pg_am')
FINGERPRINT="encode(sha256(convert_to(jsonb_build_array("+",".join(
    "(SELECT string_agg(ctid::text||xmin::text,',' ORDER BY ctid) FROM pg_catalog."+name+")" for name in CATALOGUES
)+",(SELECT jsonb_agg(to_jsonb(r) ORDER BY r.oid) FROM pg_catalog.pg_roles r))::text,'UTF8')),'hex')"
STAMP = """SELECT current_database()::text,session_user::text,current_user::text,
pg_postmaster_start_time()::text,"""+FINGERPRINT+""",
current_setting('transaction_read_only')='on',
current_setting('transaction_isolation'),pg_current_xact_id_if_assigned() IS NULL,
NOT pg_is_in_recovery(),pg_my_temp_schema()=0,
current_setting('search_path'),current_setting('quote_all_identifiers'),
current_setting('standard_conforming_strings'),current_setting('client_encoding'),
current_setting('DateStyle'),current_setting('extra_float_digits'),
current_schemas(true)::text,pg_conf_load_time()::text,current_setting('server_version_num'),
current_setting('TimeZone'),current_setting('IntervalStyle'),current_setting('bytea_output'),
current_setting('lc_numeric'),current_setting('lc_monetary')"""
# Registry rows are ordinary table data: no catalogue fingerprint covers them.
REGISTRY=r'SELECT lajur\.registri_[a-z0-9_]+\(\)'
_LIMIT=16
_AGE=3600.0
_LOCK=threading.Lock()
_ENTRIES=OrderedDict()
_PID=os.getpid()

@lru_cache(maxsize=1)
def _expected():
    """Every hash pinned for schema 76 or its successor 77, per exact query.

    Validators still compare each value with the one pin of their own version.
    """
    from . import next110_startup,combined77_startup435
    pins={}
    for source in(next110_startup,combined77_startup435):
        for q,p,e in source.catalogue_checks():
            if type(e)is str and re.fullmatch('[0-9a-f]{64}',e)and not re.fullmatch(REGISTRY,q):
                pins.setdefault(_key(q,p),set()).add(e)
    return {key:frozenset(values)for key,values in pins.items()}

def clear():
    with _LOCK:_ENTRIES.clear()

def _active(catalogue):
    if getattr(catalogue,'_global_catalogue_reuse_disabled',False):return False
    c=catalogue.connection
    info=getattr(c,'info',None)
    return (info is not None and os.getpid()==_PID and getattr(catalogue,'_reusable',True)
            and getattr(info,'transaction_status',None)==TransactionStatus.INTRANS)

def _stamp(catalogue,row):
    if type(row)is not tuple or len(row)!=24:return None
    bools=(5,7,8,9)
    if any(row[i]is not True for i in bools):return None
    if any(type(v)is not str for i,v in enumerate(row)if i not in bools):return None
    if row[6]!='repeatable read'or not re.fullmatch('[0-9a-f]{64}',row[4]):return None
    info=catalogue.connection.info
    endpoint=tuple(str(getattr(info,k,''))for k in('host','port','dbname','user'))
    return endpoint+row

def _valid(rows):
    expected=_expected()
    return (bool(rows)and len(rows)<=128 and all(
        k in expected and type(v)is tuple and len(v)==1 and type(v[0])is str
        and v[0]in expected[k] for k,v in rows.items()))

def _get(stamp,keys):
    if stamp is None:return None
    with _LOCK:
        item=_ENTRIES.get(stamp)
        if item is None:return None
        born,rows=item
        if time.monotonic()-born>=_AGE:
            _ENTRIES.pop(stamp,None);return None
        if not all(k in rows for k in keys):return None
        selected={k:rows[k]for k in keys}
        if not _valid(selected):
            _ENTRIES.pop(stamp,None);return None
        _ENTRIES.move_to_end(stamp)
        return selected

def _put(stamp,rows):
    if stamp is None or not _valid(rows):return
    with _LOCK:
        now=time.monotonic()
        old=_ENTRIES.get(stamp)
        merged=dict(old[1])if old and now-old[0]<_AGE else{}
        merged.update(rows)
        if len(merged)>128:return
        _ENTRIES[stamp]=(old[0]if old and now-old[0]<_AGE else now,merged)
        _ENTRIES.move_to_end(stamp)
        while len(_ENTRIES)>_LIMIT:_ENTRIES.popitem(last=False)

def lookup(catalogue,keys):
    # One repeatable-read snapshot: the fingerprint cannot change after this read.
    if not _active(catalogue):return None,None
    stamp=_stamp(catalogue,catalogue.connection.execute(STAMP).fetchone())
    return stamp,_get(stamp,tuple(keys))

def publish(catalogue,stamp,rows):
    if stamp is None or not _valid(rows)or not _active(catalogue):return
    _put(stamp,rows)

async def async_lookup(catalogue,keys):
    if not _active(catalogue):return None,None
    row=await(await catalogue.connection.execute(STAMP)).fetchone()
    stamp=_stamp(catalogue,row)
    return stamp,_get(stamp,tuple(keys))

async def async_publish(catalogue,stamp,rows):publish(catalogue,stamp,rows)
