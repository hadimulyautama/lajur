"""Set-based public catalogue membership and pinned registry reads.

Rows and verdicts remain owned by the current RR/read-only request. The original
JSONB serialization, SHA256 scopes and all validators remain authoritative.
"""
import json
from functools import lru_cache
import re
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


def prime_current(catalogue):
    """Read current-source metadata before a full successor selector replays it.

    This primes rows, never a ready verdict. Original pinned validators still
    run. Only a live owned RR/RO ReadSnapshot is eligible; writes, previews,
    workers, older schemas and unknown scopes retain their original path.
    """
    from .read_snapshot95 import ReadSnapshot
    from psycopg.pq import TransactionStatus
    if(not isinstance(catalogue,ReadSnapshot)or not catalogue._entered
            or not catalogue._reusable
            or catalogue.connection.info.transaction_status!=TransactionStatus.INTRANS):
        return False
    from . import next110_startup as current
    footprint=_key(current.FOOTPRINT,None)
    if footprint not in catalogue.allowed:return False
    item=prior.spec(tuple(sorted(catalogue.allowed)))
    if item is None:return False
    selected,params=item
    if(catalogue.rows.get(footprint)==(True,)
            and all(key in catalogue.rows for key in selected.values())):
        return True
    try:
        if catalogue.execute("SELECT current_setting('transaction_isolation')='repeatable read'AND current_setting('transaction_read_only')='on'").fetchone()!=(True,):
            raise ValueError('Metadata memerlukan snapshot RR/RO milik request.')
        present=catalogue.execute(current.FOOTPRINT).fetchone()
        if(type(present)is not tuple or len(present)!=1
                or type(present[0])is not bool):
            raise ValueError('Footprint metadata belum terverifikasi.')
        if present==(False,):return False
        key=next(iter(selected.values()))
        if key[1]!='null':return False
        catalogue.execute(key[0]).fetchone()
        return True
    except BaseException:
        catalogue._invalidate(permanent=True)
        raise

def fill(catalogue, key):
    if key in catalogue.rows:
        return
    item = prior.request(catalogue, key)
    if item is None:
        return
    selected, params = item
    rows = catalogue.connection.execute(QUERY, params).fetchall()
    catalogue.rows.update(prior.decoded(selected, rows))

@lru_cache(maxsize=4)
def registry_spec(keys):
    # Compiled source/SQL only, never a database row or ready verdict.
    from . import next110_startup as current
    item = prior.spec(keys)
    if item is None:
        return None
    scopes, params = item
    checks = tuple(current.catalogue_checks())
    expected = {_key(q, p): e for q, p, e in checks}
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
    return {key: expected.get(key) for key in scopes.values()}, tuple(selected), sql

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
    expected, selected, sql = item
    if key not in {k for k, q in selected} or any(catalogue.rows.get(k) != (e,) for k, e in expected.items()):
        return
    rows = catalogue.connection.execute(sql).fetchall()
    if len(rows) != len(selected) or {i for i, v in rows} != set(range(len(selected))):
        raise ValueError('Incomplete registry projection')
    result = {}
    for i, value in rows:
        if type(i) is not int or type(value) is not str or not re.fullmatch('[0-9a-f]{64}', value):
            raise ValueError('Invalid registry projection')
        result[selected[i][0]] = (value,)
    catalogue.rows.update(result)
