"""Share catalogue atom construction within ONE SQL statement.

Only the exact pinned metadata template is eligible. Every original scope,
JSON field, ordering and hash remains independently checked. Registry/RBAC
predicates remain in their original order. No database result survives a call;
the bounded cache contains generated SQL text only, never tenant/session data.
"""
import hashlib
import re
from functools import lru_cache

TEMPLATE_SHA = '89b75b13ba1b989c95fd5d2d0126a550c758a938f00e4ded75058110048fc672'
MARKER = 'metadata AS(SELECT jsonb_build_object('

def closing(text, start):
    assert text[start] == '('
    depth, quoted, index = 0, False, start
    while index < len(text):
        char = text[index]
        if char == "'":
            if quoted and index + 1 < len(text) and text[index + 1] == "'":
                index += 2
                continue
            quoted = not quoted
        elif not quoted:
            if char == '(':
                depth += 1
            elif char == ')':
                depth -= 1
                if depth == 0:
                    return index
        index += 1
    raise ValueError('Unclosed known metadata expression')

def top_positions(text, token):
    depth, quoted, index = 0, False, 0
    while index < len(text):
        char = text[index]
        if char == "'":
            if quoted and index + 1 < len(text) and text[index + 1] == "'":
                index += 2
                continue
            quoted = not quoted
        elif not quoted:
            if char == '(':
                depth += 1
            elif char == ')':
                depth -= 1
            elif depth == 0 and text.startswith(token, index):
                yield index
        index += 1

def split_top(text):
    cuts = [-1, *top_positions(text, ','), len(text)]
    return [text[a + 1:b].strip() for a, b in zip(cuts, cuts[1:])]

def scope(query, kind):
    field = 'c.relname' if kind == 'rels' else 'p.proname'
    match = re.search(re.escape(field) + r' IN\(([^)]*)\)', query)
    if not match:
        raise ValueError('Known catalogue scope required')
    names = re.findall(r"'([a-z0-9_]+)'", match[1])
    assert ','.join("'" + name + "'" for name in names) == match[1]
    return names

def normalized(query):
    query = re.sub(r'c.relname IN\([^)]*\)', 'c.relname IN(__RELS__)', query, count=1)
    return re.sub(r'p.proname IN\([^)]*\)', 'p.proname IN(__FUNCS__)', query, count=1)

def body_parts(query):
    start = query.index(MARKER) + len(MARKER) - 1
    end = closing(query, start)
    parts = split_top(query[start + 1:end])
    assert len(parts) == 14
    return start, end, {parts[i].strip("'"): parts[i + 1] for i in range(0, len(parts), 2)}

def aggregate_parts(expression):
    text = expression[1:-1].strip()
    assert text.startswith('SELECT jsonb_agg(')
    start = text.index('(')
    end = closing(text, start)
    inside = text[start + 1:end]
    order = list(top_positions(inside, ' ORDER BY '))
    assert len(order) == 1
    return inside[:order[0]], text[end + 1:].strip()

@lru_cache(maxsize=4)
def compile_batch(checks):
    checks = tuple(checks)
    catalogues = [query for query, params, expected in checks if query.startswith('WITH rels AS')]
    assert catalogues and all(hashlib.sha256(normalized(query).encode()).hexdigest() == TEMPLATE_SHA for query in catalogues)
    all_rels = sorted({name for query in catalogues for name in scope(query, 'rels')})
    all_funcs = sorted({name for query in catalogues for name in scope(query, 'funcs')})
    literals = lambda names: ','.join("'" + name + "'" for name in names)
    ctes = [
        "__p95_rels AS MATERIALIZED(SELECT c.* FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname IN(" + literals(all_rels) + '))',
        "__p95_funcs AS MATERIALIZED(SELECT p.* FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname IN(" + literals(all_funcs) + '))',
        "__p95_fks AS MATERIALIZED(SELECT c.* FROM pg_constraint c WHERE c.conrelid IN(SELECT oid FROM __p95_rels)AND c.contype='f')",
    ]
    _, _, categories = body_parts(catalogues[-1])
    layouts = {
        'relations': ('r.oid AS relid,r.relname AS k1', 's.k1'),
        'columns': ('r.oid AS relid,r.relname AS k1,a.attnum AS k2', 's.k1,s.k2'),
        'constraints': ('r.oid AS relid,r.relname AS k1,c.conname AS k2', 's.k1,s.k2'),
        'indexes': ('r.oid AS relid,r.relname AS k1,pg_get_indexdef(i.indexrelid)AS k2', 's.k1,s.k2'),
        'policies': ('r.oid AS relid,r.relname AS k1,p.polname AS k2', 's.k1,s.k2'),
        'functions': ('p.oid AS fnid,p.proname AS k1,oidvectortypes(p.proargtypes)AS k2', 's.k1,s.k2'),
    }
    projected = {}
    for name, expression in categories.items():
        value, source = aggregate_parts(expression)
        if name == 'triggers':
            start = source.index('(')
            end = closing(source, start)
            nested = source[start + 1:end]
            assert nested.startswith('SELECT ')
            position = next(top_positions(nested, ' FROM '))
            value = nested[7:position].strip()
            assert value.endswith(' v')
            value = value[:-2]
            source = nested[position:].strip()
            fields = 't.tgrelid AS relid,t.tgconstraint AS constraintid'
            order = 's.value::text'
            condition = 's.relid IN(SELECT oid FROM rels)OR s.constraintid IN(SELECT oid FROM fks)'
        else:
            fields, order = layouts[name]
            condition = 's.fnid IN(SELECT oid FROM funcs)' if name == 'functions' else 's.relid IN(SELECT oid FROM rels)'
        for old, new in [('rels', '__p95_rels'), ('funcs', '__p95_funcs'), ('fks', '__p95_fks')]:
            source = re.sub(r'\b' + old + r'\b', new, source)
        ctes.append('__p95_' + name + ' AS MATERIALIZED(SELECT ' + fields + ',' + value + ' AS value ' + source + ')')
        projected[name] = "'" + name + "',(SELECT jsonb_agg(s.value ORDER BY " + order + ')FROM __p95_' + name + ' s WHERE ' + condition + ')'
    params = tuple(value for query, values, expected in checks if values is not None for value in values)
    selects = []
    for index, (query, values, expected) in enumerate(checks):
        if query.startswith('WITH rels AS'):
            start, end, original_categories = body_parts(query)
            assert list(original_categories) == list(categories)
            query = query[:start + 1] + ','.join(projected[name] for name in categories) + query[end:]
        if params and values is None:
            query = query.replace('%', '%%')
        selects.append('(' + query + ') AS c' + str(index))
    return 'WITH ' + ','.join(ctes) + ' SELECT ' + ','.join(selects), params or None


def _catalogues(checks):
    return tuple((query, None, expected) for query, params, expected in checks
                 if params is None and query.startswith('WITH rels AS'))


def _plan(checks):
    return _catalogue_plan(_catalogues(checks))


@lru_cache(maxsize=4)
def _catalogue_plan(catalogues):
    if not catalogues:
        return None
    # Unknown templates use the unchanged original checks. This is a fallback
    # to stricter existing validation, never permission to skip validation.
    if not all(hashlib.sha256(normalized(q).encode()).hexdigest() == TEMPLATE_SHA
               for q, _, _ in catalogues):
        return None
    return compile_batch(catalogues), {q: i for i, (q, _, _) in enumerate(catalogues)}


def _matches(row, expected):
    return (type(row) is tuple and len(row) == 1
            and type(row[0]) is type(expected) and row[0] == expected)


def matches(connection, checks):
    checks = tuple(checks)
    plan = _plan(checks)
    values = None
    for query, params, expected in checks:
        if plan is not None and query in plan[1] and params is None:
            if values is None:
                from .health_catalogue import HealthCatalogue
                if isinstance(connection, HealthCatalogue):
                    values = connection.read_catalogues(_catalogues(checks))
                else:
                    sql, bindings = plan[0]
                    values = connection.execute(sql, bindings).fetchone()
                if type(values) is not tuple or len(values) != len(plan[1]):
                    return False
            row = (values[plan[1][query]],)
        else:
            row = connection.execute(query, params).fetchone()
        if not _matches(row, expected):
            return False
    return True


async def async_matches(connection, checks):
    checks = tuple(checks)
    plan = _plan(checks)
    values = None
    for query, params, expected in checks:
        if plan is not None and query in plan[1] and params is None:
            if values is None:
                sql, bindings = plan[0]
                values = await (await connection.execute(sql, bindings)).fetchone()
                if type(values) is not tuple or len(values) != len(plan[1]):
                    return False
            row = (values[plan[1][query]],)
        else:
            row = await (await connection.execute(query, params)).fetchone()
        if not _matches(row, expected):
            return False
    return True
