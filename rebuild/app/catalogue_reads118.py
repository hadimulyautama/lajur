"""Pinned registry reads batched inside one owned RR/read-only snapshot.

The original PostgreSQL catalogue hashes and every validator remain authoritative.
No ready verdict, business row or authorization result is cached across requests.
"""
import json
import re
from . import catalogue_projection111 as prior
from .health_catalogue import _key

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
