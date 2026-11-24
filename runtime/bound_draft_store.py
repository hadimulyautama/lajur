"""Unregistered candidate: drafts and their audit share one bound PG transaction.

Requires the separately reviewed RLS, effective role ACL and database authority
function. This module neither configures Django nor enables hosted readiness.
"""
from contextlib import contextmanager
from uuid import UUID, uuid4
from psycopg.types.json import Jsonb
from hosted_request_binding import require_binding
from draft_fence import acquire_draft
from standalone_target_registry import server_role
from verified_standalone import _validate
from verified_standalone import _ledger_marker
from draft_catalog_guard import check_necessary_draft_catalog


class DraftUnavailable(Exception):
    pass


class DraftConflict(DraftUnavailable):
    pass


def _uuid(value):
    value = str(value)
    if str(UUID(value)) != value:
        raise ValueError('invalid identifier')
    return value


@contextmanager
def _bound_transaction(registry, company):
    company = _uuid(company)
    binding = require_binding(company)
    _validate(registry)
    matches = [b for b in registry.bindings
               if (b.actor, b.company) == (binding.user_id, company)]
    if len(matches) != 1:
        raise DraftUnavailable('Draft access unavailable')
    selected = matches[0]
    try:
        conn = server_role(registry.target, selected.role, selected.secret).open_connection()
    except ValueError:
        raise DraftUnavailable('Draft access unavailable') from None
    try:
        with conn.transaction():
            try:
                _ledger_marker(conn, registry)
                acquire_draft(conn, binding, selected.role)
                check_necessary_draft_catalog(conn, selected.role, binding.company_id, binding.user_id)
            except ValueError:
                raise DraftUnavailable('Draft access unavailable') from None
            yield conn, binding
    finally:
        conn.close()


def list_drafts(registry, company):
    with _bound_transaction(registry, company) as (conn, _):
        return conn.execute('SELECT id,date_text,description,lines,revision,updated_at,archived_at '
                            'FROM lajur_identity.django_runtime_manualjournaldraft '
                            'WHERE company_id=%s ORDER BY updated_at DESC LIMIT 100',
                            (company,)).fetchall()


def get_draft(registry, company, draft_id):
    draft_id = _uuid(draft_id)
    with _bound_transaction(registry, company) as (conn, _):
        row = conn.execute('SELECT id,date_text,description,lines,revision,updated_at,archived_at '
                           'FROM lajur_identity.django_runtime_manualjournaldraft '
                           'WHERE company_id=%s AND id=%s', (company, draft_id)).fetchone()
        if row is None:
            raise DraftUnavailable('Draft unavailable')
        return row


def accounts(registry, company):
    with _bound_transaction(registry, company) as (conn, _):
        rows=conn.execute('SELECT id,code,name FROM lajur_ledger.accounts '
                          'WHERE company_id=%s AND active=1 ORDER BY code LIMIT 501',(company,)).fetchall()
        if len(rows)>500 or any(len(row)!=3 or any(not isinstance(v,str) or not v for v in row) for row in rows):
            raise DraftUnavailable('Accounts unavailable')
        return [(account,code+' — '+name) for account,code,name in rows]


def change(registry, company, operation, *, payload=None, draft_id=None, revision=None):
    if operation not in {'create', 'update', 'archive', 'restore'}:
        raise DraftUnavailable('Draft operation unavailable')
    if operation == 'create':
        if draft_id is not None or revision is not None:
            raise DraftUnavailable('Draft operation unavailable')
        draft_id = str(uuid4())
    else:
        draft_id = _uuid(draft_id)
        if type(revision) is not int or revision < 1:
            raise DraftUnavailable('Draft operation unavailable')
    if operation in {'create', 'update'}:
        from django_runtime.manual_drafts import _payload
        date, description, lines = _payload(payload)
    with _bound_transaction(registry, company) as (conn, binding):
        if operation == 'create':
            row = conn.execute('INSERT INTO lajur_identity.django_runtime_manualjournaldraft '
                '(id,company_id,created_by_id,date_text,description,lines,revision,updated_at,archived_at) '
                'VALUES (%s,%s,%s,%s,%s,%s,1,pg_catalog.now(),NULL) RETURNING id,revision',
                (draft_id, company, binding.user_id, date, description, Jsonb(lines))).fetchone()
        elif operation == 'update':
            row = conn.execute('UPDATE lajur_identity.django_runtime_manualjournaldraft '
                'SET date_text=%s,description=%s,lines=%s,revision=revision+1,updated_at=pg_catalog.now() '
                'WHERE id=%s AND company_id=%s AND revision=%s AND archived_at IS NULL RETURNING id,revision',
                (date, description, Jsonb(lines), draft_id, company, revision)).fetchone()
        elif operation == 'archive':
            row = conn.execute('UPDATE lajur_identity.django_runtime_manualjournaldraft '
                'SET archived_at=pg_catalog.now(),updated_at=pg_catalog.now(),revision=revision+1 '
                'WHERE id=%s AND company_id=%s AND revision=%s AND archived_at IS NULL RETURNING id,revision',
                (draft_id, company, revision)).fetchone()
        else:
            row = conn.execute('UPDATE lajur_identity.django_runtime_manualjournaldraft '
                'SET archived_at=NULL,updated_at=pg_catalog.now(),revision=revision+1 '
                'WHERE id=%s AND company_id=%s AND revision=%s AND archived_at IS NOT NULL RETURNING id,revision',
                (draft_id, company, revision)).fetchone()
        if row is None:
            if operation != 'create' and conn.execute(
                'SELECT 1 FROM lajur_identity.django_runtime_manualjournaldraft '
                'WHERE id=%s AND company_id=%s', (draft_id, company)).fetchone() is not None:
                raise DraftConflict('Draft revision changed')
            raise DraftUnavailable('Draft unavailable or revision changed')
        # The database AFTER trigger appends the event in this same transaction.
        # No audit fields are accepted from this connection.
        return str(row[0]), row[1]
