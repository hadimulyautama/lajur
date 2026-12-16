"""Exact catalogue hashes assembled from canonical public element text.

Only owned web RR/RO snapshots use this projection. Worker/startup checks keep
their existing bounded projection. No database result survives the request.
"""
import hashlib
import json
import re
from . import catalogue_projection111 as prior
from .health_catalogue import _key

KINDS = ('columns', 'indexes', 'policies', 'triggers', 'functions', 'relations', 'constraints')

def _sql():
    prefix = prior.QUERY.split(',\n metadata AS(', 1)[0]
    if prefix == prior.QUERY:
        raise RuntimeError('Exact catalogue projection required')
    branches = []
    for kind, order in (
        ('columns', 'name,attnum'), ('indexes', 'name,definition'),
        ('policies', 'name,polname'), ('functions', 'name,signature'),
        ('relations', 'name'), ('constraints', 'name,conname'),
    ):
        member = 'functions' if kind == 'functions' else 'relations'
        branches.append("SELECT '" + kind + "'::text AS kind,row_number()OVER(ORDER BY " + order + ") AS ordinal,"
            "ARRAY(SELECT key FROM scope_inputs WHERE t.name=ANY(" + member + ")ORDER BY key) AS keys,txt FROM " + kind + "_text t")
    branches.append("SELECT 'triggers'::text,ordinal,ARRAY(SELECT key FROM scope_inputs s WHERE "
        "t.relid IN(SELECT oid FROM rels WHERE relname=ANY(s.relations))OR "
        "t.tgconstraint IN(SELECT oid FROM fk_members WHERE name=ANY(s.relations))ORDER BY key),txt FROM triggers_text t")
    return (prefix + ",\n elements AS(" + " UNION ALL ".join(branches) + ")\n SELECT * FROM(SELECT '__layout__'::text AS kind,0::bigint AS ordinal,"
         "ARRAY(SELECT key FROM scope_inputs ORDER BY key)AS keys,(SELECT matches::text FROM format_layout)AS txt "
        "UNION ALL SELECT kind,ordinal,keys,txt FROM elements)out_rows ORDER BY CASE WHEN kind='__layout__'THEN 0 ELSE 1 END,kind,ordinal")

QUERY = _sql()

def decoded(selected, rows):
    if not rows or rows[0] != ('__layout__', 0, sorted(selected), 'true'):
        raise ValueError('Canonical catalogue layout unavailable')
    parts = {key: {kind: [] for kind in KINDS} for key in selected}
    previous = {}
    for kind, ordinal, keys, txt in rows[1:]:
        if (kind not in KINDS or type(ordinal) is not int or ordinal <= previous.get(kind, 0)
                or type(keys) is not list or len(keys) != len(set(keys))
                or any(key not in selected for key in keys) or type(txt) is not str):
            raise ValueError('Invalid canonical catalogue elements')
        previous[kind] = ordinal
        if not isinstance(json.loads(txt), (list, dict)):
            raise ValueError('Invalid canonical catalogue element type')
        for key in keys:
            parts[key][kind].append(txt)
    result = {}
    for key, kinds in parts.items():
        body = '{' + ', '.join('"' + kind + '": ' +
            ('[' + ', '.join(kinds[kind]) + ']' if kinds[kind] else 'null') for kind in KINDS) + '}'
        result[selected[key]] = (hashlib.sha256(body.encode()).hexdigest(),)
    return result

def fill(catalogue, key):
    if key in catalogue.rows:
        return
    item = prior.request(catalogue, key)
    if item is None:
        return
    selected, params = item
    rows = catalogue.connection.execute(QUERY, params).fetchall()
    # An unsupported PostgreSQL JSONB layout retains the original exact path.
    if rows and rows[0][0] == '__layout__' and rows[0][3] == 'false':
        prior.fill(catalogue, key)
        return
    catalogue.rows.update(decoded(selected, rows))

def registries(catalogue, key):
    """Batch only pinned read-only registry expressions after full scope parity."""
    if key in catalogue.rows:
        return
    from . import next110_startup as current
    if catalogue.rows.get(_key(current.FOOTPRINT, None)) != (True,):
        return
    checks = tuple(current.catalogue_checks())
    spec = prior.spec(tuple(sorted(catalogue.allowed)))
    if spec is None:
        return
    scopes = spec[0]
    expected = {_key(q, p): e for q, p, e in checks}
    if any(catalogue.rows.get(k) != (expected.get(k),) for k in scopes.values()):
        return
    functions = set()
    for scope in json.loads(spec[1][0]):
        functions.update(scope['functions'])
    selected = []
    for query, params, value in checks:
        match = re.fullmatch(r'SELECT lajur\.(registri_[a-z0-9_]+)\(\)', query)
        if (params is None and match and match[1] in functions
                and type(value) is str and re.fullmatch('[0-9a-f]{64}', value)):
            selected.append((_key(query, params), query))
    if key not in {k for k, q in selected} or len(selected) > 64:
        return
    sql = ' UNION ALL '.join('SELECT ' + str(i) + '::integer AS ordinal,(' + q + ')::text AS value' for i, (k, q) in enumerate(selected))
    rows = catalogue.connection.execute(sql).fetchall()
    if len(rows) != len(selected) or {i for i, v in rows} != set(range(len(selected))):
        raise ValueError('Incomplete registry projection')
    result = {}
    for i, value in rows:
        if type(i) is not int or type(value) is not str or not re.fullmatch('[0-9a-f]{64}', value):
            raise ValueError('Invalid registry projection')
        result[selected[i][0]] = (value,)
    catalogue.rows.update(result)
