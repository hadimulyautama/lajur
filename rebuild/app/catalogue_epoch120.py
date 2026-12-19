"""Reuse only pinned catalogue hashes behind a conservative live change stamp.

No business rows, permission/session decisions, tenant bindings or ready booleans
are cached. Any cluster write invalidates the stamp, not just schema migrations.
Cache misses retain the complete existing validators, including on older schemas.
"""
import os,re,threading,time
from collections import OrderedDict
from functools import lru_cache
from psycopg.pq import TransactionStatus
from .health_catalogue import _key

STAMP = """SELECT current_database()::text,session_user::text,current_user::text,
pg_postmaster_start_time()::text,pg_current_snapshot()::text,
CASE WHEN NOT pg_is_in_recovery() THEN pg_current_wal_insert_lsn()::text END,
current_setting('transaction_read_only')='on',
current_setting('transaction_isolation'),pg_current_xact_id_if_assigned() IS NULL,
NOT pg_is_in_recovery(),pg_my_temp_schema()=0,
current_setting('search_path'),current_setting('quote_all_identifiers'),
current_setting('standard_conforming_strings'),current_setting('client_encoding'),
current_setting('DateStyle'),current_setting('extra_float_digits'),
current_schemas(true)::text,pg_conf_load_time()::text,current_setting('server_version_num'),
NOT EXISTS(SELECT FROM pg_locks WHERE locktype='transactionid' AND mode='ExclusiveLock'
AND granted AND pid IS DISTINCT FROM pg_backend_pid()),
current_setting('TimeZone'),current_setting('IntervalStyle'),current_setting('bytea_output'),
current_setting('lc_numeric'),current_setting('lc_monetary')"""
_LIMIT=16
_AGE=60.0
_LOCK=threading.Lock()
_ENTRIES=OrderedDict()
_PID=os.getpid()

@lru_cache(maxsize=1)
def _expected():
    from . import next110_startup
    return {_key(q,p):e for q,p,e in next110_startup.catalogue_checks()
            if type(e)is str and re.fullmatch('[0-9a-f]{64}',e)}

def clear():
    with _LOCK:_ENTRIES.clear()

def _active(catalogue):
    if getattr(catalogue,'_global_catalogue_reuse_disabled',False):return False
    c=catalogue.connection
    info=getattr(c,'info',None)
    return (info is not None and os.getpid()==_PID and getattr(catalogue,'_reusable',True)
            and getattr(info,'transaction_status',None)==TransactionStatus.INTRANS)

def _stamp(catalogue,row):
    if type(row)is not tuple or len(row)!=26:return None
    bools=(6,8,9,10,20)
    if any(row[i]is not True for i in bools):return None
    if any(type(v)is not str for i,v in enumerate(row)if i not in bools):return None
    if row[7]!='repeatable read':return None
    # In-progress/prepared transactions make the marker unsuitable for reuse.
    # Snapshot + live WAL insert point catches commits, aborts and shared-catalog
    # changes; WAL is sampled again before publishing a complete successful read.
    parts=row[4].split(':')
    if len(parts)!=3 or not parts[0].isdigit()or parts[0]!=parts[1]or parts[2]:return None
    if not re.fullmatch('[0-9A-F]+/[0-9A-F]+',row[5]):return None
    info=catalogue.connection.info
    endpoint=tuple(str(getattr(info,k,''))for k in('host','port','dbname','user'))
    return endpoint+row

def _valid(rows):
    expected=_expected()
    return (bool(rows)and len(rows)<=128 and all(
        k in expected and type(v)is tuple and len(v)==1 and type(v[0])is str
        and v[0]==expected[k] for k,v in rows.items()))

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
    if not _active(catalogue):return None,None
    stamp=_stamp(catalogue,catalogue.connection.execute(STAMP).fetchone())
    cached=_get(stamp,tuple(keys))
    if cached is not None and _stamp(catalogue,catalogue.connection.execute(STAMP).fetchone())!=stamp:
        cached=None
    return stamp,cached

def publish(catalogue,stamp,rows):
    if stamp is None or not _valid(rows)or not _active(catalogue):return
    if _stamp(catalogue,catalogue.connection.execute(STAMP).fetchone())==stamp:
        _put(stamp,rows)

async def async_lookup(catalogue,keys):
    if not _active(catalogue):return None,None
    row=await(await catalogue.connection.execute(STAMP)).fetchone()
    stamp=_stamp(catalogue,row)
    cached=_get(stamp,tuple(keys))
    if cached is not None:
        confirm=await(await catalogue.connection.execute(STAMP)).fetchone()
        if _stamp(catalogue,confirm)!=stamp:cached=None
    return stamp,cached

async def async_publish(catalogue,stamp,rows):
    if stamp is None or not _valid(rows)or not _active(catalogue):return
    row=await(await catalogue.connection.execute(STAMP)).fetchone()
    if _stamp(catalogue,row)==stamp:_put(stamp,rows)
