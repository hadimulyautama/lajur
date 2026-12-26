"""Set-based public catalogue membership and pinned registry reads.

Rows and verdicts remain owned by the current RR/read-only request. The original
JSONB serialization, SHA256 scopes and all validators remain authoritative.
"""
import json
from functools import lru_cache
import re,os,threading
from contextlib import contextmanager
from . import catalogue_projection111 as prior
from .health_catalogue import _key

def _query():
    sql = prior.QUERY
    anchor = ',\n rels AS MATERIALIZED'
    if sql.count(anchor) != 1:
        raise RuntimeError('Exact catalogue projection required')
    members = (",\n scope_relations AS MATERIALIZED(SELECT DISTINCT key,unnest(relations)AS member_name FROM scope_inputs),"
               "\n scope_functions AS MATERIALIZED(SELECT DISTINCT key,unnest(functions)AS member_name FROM scope_inputs)")
    sql = sql.replace(anchor, members + anchor)
    for table in ('columns', 'indexes', 'policies', 'relations', 'constraints', 'functions'):
        scope = 'functions' if table == 'functions' else 'relations'
        old = 'FROM ' + table + '_text WHERE name=ANY(s.' + scope + ')'
        new = 'FROM ' + table + '_text JOIN scope_' + scope + ' scope_member ON scope_member.member_name=name AND scope_member.key=s.key'
        if sql.count(old) != 1:
            raise RuntimeError('Exact canonical element projection required')
        sql = sql.replace(old, new)
    # The fallback JSONB branch uses *_meta; preserve it too.
    for table in ('column', 'index', 'policy', 'relation', 'constraint', 'function'):
        scope = 'functions' if table == 'function' else 'relations'
        old = 'FROM ' + table + '_meta WHERE name=ANY(s.' + scope + ')'
        new = 'FROM ' + table + '_meta JOIN scope_' + scope + ' scope_member ON scope_member.member_name=name AND scope_member.key=s.key'
        if sql.count(old) != 1:
            raise RuntimeError('Exact fallback projection required')
        sql = sql.replace(old, new)
    for table, name in (('rels','relname'), ('fk_members','name')):
        old = 'FROM ' + table + ' WHERE ' + name + '=ANY(s.relations)'
        new = 'FROM ' + table + ' JOIN scope_relations scope_member ON scope_member.member_name=' + name + ' AND scope_member.key=s.key'
        if sql.count(old) != 2:
            raise RuntimeError('Exact trigger membership required')
        sql = sql.replace(old, new)
    return sql
QUERY = _query()

# The existing async worker projection already serializes cache fills. Queue
# synchronous read cohorts too, then perform the unchanged fresh lookup inside.
# No DB result, authorization or ready verdict is added to this process lock.
_COHORT_LOCK=threading.Lock()
_COHORT_PID=os.getpid()
_COHORT_WAIT=8.0

@contextmanager
def _cohort(catalogue,keys):
    from . import catalogue_epoch120 as reuse
    keys=tuple(keys)
    stamp,cached=reuse.lookup(catalogue,keys)
    # Normal cache hits and noneligible/writable contexts never queue.
    if cached is not None or stamp is None:
        yield stamp,cached
        return
    acquired=(os.getpid()==_COHORT_PID and _COHORT_LOCK.acquire(timeout=_COHORT_WAIT))
    try:
        # The previous owner may have filled the cache or the live marker may
        # have changed while this request waited. Read and confirm it afresh.
        yield reuse.lookup(catalogue,keys)
    finally:
        if acquired:_COHORT_LOCK.release()


@lru_cache(maxsize=1)
def _successor():
    from . import combined77_startup435 as current
    query, params, value = tuple(current.catalogue_checks())[-1]
    return _key(query, params), query, _key(current.FOOTPRINT, None)

# The successor check derives from the catalogue and from these two registry rows.
_SUCCESSOR_REGISTRIES = 'SELECT lajur.registri_ppn_pasangan75(),lajur.registri_inti_keuangan74()'

def _fill_successor(catalogue):
    """Reuse the successor hash only beside freshly read registry rows."""
    from . import catalogue_epoch120 as reuse
    key, query, footprint = _successor()
    if catalogue.rows.get(footprint) != (True,):
        return
    registries = catalogue.connection.execute(_SUCCESSOR_REGISTRIES).fetchone()
    if type(registries) is not tuple or any(
            type(value) is not str or "'" + value + "'" not in query for value in registries):
        return
    with _cohort(catalogue, (key,)) as (stamp, cached):
        if cached is None:
            cached = {key: catalogue.connection.execute(query).fetchone()}
            reuse.publish(catalogue, stamp, cached)
        catalogue.rows.update(cached)

def fill(catalogue, key):
    if key in catalogue.rows:
        return
    if key == _successor()[0]:
        return _fill_successor(catalogue)
    item = prior.request(catalogue, key)
    if item is None:
        return
    selected, params = item
    from . import catalogue_epoch120 as reuse
    with _cohort(catalogue,selected.values()) as (stamp,cached):
        if cached is not None:
            catalogue.rows.update(cached)
            return
        rows = catalogue.connection.execute(QUERY, params).fetchall()
        result = prior.decoded(selected, rows)
        reuse.publish(catalogue, stamp, result)
        catalogue.rows.update(result)

@lru_cache(maxsize=4)
def registry_spec(keys):
    # Compiled source/SQL only, never a database row or ready verdict.
    from . import next110_startup as current
    item = prior.spec(keys)
    if item is None:
        return None
    scopes, params = item
    from . import combined77_startup435 as successor
    checks = tuple(current.catalogue_checks())
    # The installed schema matches every pin of 76 or every pin of its successor.
    versions = tuple({_key(q, p): e for q, p, e in source} for source in (checks, successor.catalogue_checks()))
    functions = set()
    for scope in json.loads(params[0]):
        functions.update(scope['functions'])
    selected = []
    for query, params, value in checks:
        match = re.fullmatch(r'SELECT lajur\.(registri_[a-z0-9_]+)\(\)', query)
        if (params is None and match and match[1] in functions
                and type(value) is str and re.fullmatch('[0-9a-f]{64}', value)):
            selected.append((_key(query, params), query))
    if not 2 <= len(selected) <= 64:
        return None
    sql = ' UNION ALL '.join('SELECT ' + str(i) + '::integer AS ordinal,(' + q + ')::text AS value' for i, (k, q) in enumerate(selected))
    return tuple({key: pins.get(key) for key in scopes.values()} for pins in versions), tuple(selected), sql

def registries(catalogue, key):
    """Batch only pinned registry expressions after every scope matches."""
    if key in catalogue.rows or not re.fullmatch(r'SELECT lajur\.registri_[a-z0-9_]+\(\)', key[0]):
        return
    from . import next110_startup as current
    if catalogue.rows.get(_key(current.FOOTPRINT, None)) != (True,):
        return
    item = registry_spec(tuple(sorted(catalogue.allowed)))
    if item is None:
        return
    versions, selected, sql = item
    if key not in {k for k, q in selected} or not any(
            all(catalogue.rows.get(k) == (e,) for k, e in expected.items()) for expected in versions):
        return
    # Registry rows are table data, so every request reads them again.
    rows = catalogue.connection.execute(sql).fetchall()
    if len(rows) != len(selected) or {i for i, v in rows} != set(range(len(selected))):
        raise ValueError('Incomplete registry projection')
    result = {}
    for i, value in rows:
        if type(i) is not int or type(value) is not str or not re.fullmatch('[0-9a-f]{64}', value):
            raise ValueError('Invalid registry projection')
        result[selected[i][0]] = (value,)
    catalogue.rows.update(result)
