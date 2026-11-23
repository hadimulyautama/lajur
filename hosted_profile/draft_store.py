"""Candidate nonposting draft storage, closed unless a verified registry exists.

The identity connection supplies only a fresh UI scope. The database fence
must recheck actor, company, admission, and role inside the write transaction.
This module is not registered as a route or enabled by the hosted profile.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import UUID, uuid4

from django.core.exceptions import PermissionDenied, ValidationError
from psycopg.pq import TransactionStatus
from psycopg.types.json import Jsonb
from .company_context import active_membership, draft_access
from .draft_catalog_guard import check_necessary_draft_catalog


@dataclass(frozen=True)
class _Binding:
    actor: str
    company: str
    role: str


def _payload(value):
    if type(value) is not dict or set(value) != {'date', 'description', 'lines'}:
        raise ValidationError('Draf tidak valid.')
    date, description, lines = value['date'], value['description'], value['lines']
    if type(date) is not str or len(date) > 10 or type(description) is not str or len(description) > 500:
        raise ValidationError('Draf tidak valid.')
    if type(lines) is not list or len(lines) > 50:
        raise ValidationError('Draf tidak valid.')
    for line in lines:
        if type(line) is not dict or set(line) != {'account_id', 'debit', 'credit', 'description'}:
            raise ValidationError('Draf tidak valid.')
        if any(type(line[k]) is not str or len(line[k]) > limit for k, limit in
               (('account_id', 200), ('debit', 32), ('credit', 32), ('description', 300))):
            raise ValidationError('Draf tidak valid.')
    return date, description, lines


def _fence(connection, binding):
    state = 'SELECT session_user,current_user,pg_catalog.pg_current_xact_id()::text,pg_catalog.pg_backend_pid()'
    if connection.info.transaction_status != TransactionStatus.INTRANS:
        raise PermissionDenied
    before = connection.execute(state).fetchone()
    if (not isinstance(before, tuple) or len(before) != 4 or before[:2] != (binding.role, binding.role)
        or not isinstance(before[2], str) or not before[2].isdigit()
        or type(before[3]) is not int or before[3] != connection.info.backend_pid):
        raise PermissionDenied
    rows = connection.execute('SELECT actor_id,company_id,ledger_role,backend_pid,allowed FROM lajur_identity.lock_draft_authority()').fetchall()
    if connection.execute(state).fetchone() != before or len(rows) != 1:
        raise PermissionDenied
    actor, company, role, pid, allowed = rows[0]
    if ((str(actor), str(company), role, pid) != (binding.actor, binding.company, binding.role, before[3])
        or type(pid) is not int or allowed is not True):
        raise PermissionDenied
    if connection.info.transaction_status != TransactionStatus.INTRANS:
        raise PermissionDenied
    check_necessary_draft_catalog(connection, binding.role, binding.company, binding.actor)


def _check_account_scope(connection, company):
    """Require the canonical ledger's tenant policy before reading accounts."""
    relation = connection.execute(
        "SELECT c.relrowsecurity,c.relforcerowsecurity,pg_catalog.pg_has_role(current_user,c.relowner,'MEMBER'),"
        "pg_catalog.has_table_privilege(current_user,c.oid,'SELECT') "
        "FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace "
        "WHERE n.nspname='ledger' AND c.relname='accounts' AND c.relkind='r'").fetchall()
    if len(relation) != 1 or tuple(relation[0]) != (True, True, False, True):
        raise PermissionDenied
    policies = connection.execute(
        "SELECT p.polcmd,p.polpermissive,pg_catalog.pg_get_expr(p.polqual,p.polrelid),"
        "((SELECT oid FROM pg_catalog.pg_roles WHERE rolname=current_user)=ANY(p.polroles) "
        "AND NOT (0::oid=ANY(p.polroles))) "
        "FROM pg_catalog.pg_policy p WHERE p.polrelid='ledger.accounts'::pg_catalog.regclass "
        "AND (0::oid=ANY(p.polroles) OR (SELECT oid FROM pg_catalog.pg_roles WHERE rolname=current_user)=ANY(p.polroles))").fetchall()
    if len(policies) != 1:
        raise PermissionDenied
    command, permissive, expression, exact_role = policies[0]
    normalized = ''.join(c for c in (expression or '').lower() if not c.isspace() and c not in '()')
    canonical = {'company_id=ledger.current_company', 'company_id=selectledger.current_companyascurrent_company'}
    if command not in {'r', '*'} or permissive is not True or exact_role is not True or normalized not in canonical:
        raise PermissionDenied
    if tuple(connection.execute('SELECT ledger.current_company()::text').fetchone() or ()) != (company,):
        raise PermissionDenied


def _validate_accounts(connection, company, lines):
    """Only accept account IDs visible through the canonical tenant policy."""
    requested = {line['account_id'] for line in lines if line['account_id']}
    if not requested:
        return
    _check_account_scope(connection, company)
    rows = connection.execute('SELECT id FROM ledger.accounts WHERE company_id=%s AND active=1 AND id=ANY(%s)',
                              (company, list(requested))).fetchall()
    if {row[0] for row in rows} != requested:
        raise ValidationError('Rekening tidak tersedia untuk perusahaan ini.')


@contextmanager
def _write_transaction(request):
    member = active_membership(request)
    if not draft_access(member)[1]:
        raise PermissionDenied
    actor, company = str(member.user_id), str(member.company_id)
    try:
        # Fixed imports, not a caller-supplied provider or untrusted environment.
        from .registry import current_registry
        from .identity_target import verify_identity_registry
        from verified_standalone import _validate
        from standalone_target_registry import server_role
        registry = current_registry()
        _validate(registry)
        verify_identity_registry(registry)
        matches = [b for b in registry.bindings if (b.actor, b.company) == (actor, company)]
        if len(matches) != 1 or matches[0].role == registry.identity_role:
            raise ValueError
        selected = matches[0]
        connection = server_role(registry.target, selected.role, selected.secret).open_connection()
    except Exception:
        raise PermissionDenied from None
    try:
        with connection.transaction():
            try:
                _fence(connection, _Binding(actor, company, selected.role))
            except Exception:
                raise PermissionDenied from None
            yield connection, actor, company
    finally:
        connection.close()


def create(request, payload):
    date, description, lines = _payload(payload)
    with _write_transaction(request) as (connection, actor, company):
        _validate_accounts(connection, company, lines)
        draft_id = str(uuid4())
        row = connection.execute(
            'INSERT INTO lajur_identity.django_runtime_manualjournaldraft '
            '(id,company_id,created_by_id,date_text,description,lines,revision,updated_at,archived_at) '
            'VALUES (%s,%s,%s,%s,%s,%s,1,pg_catalog.now(),NULL) RETURNING id,revision',
            (draft_id, company, actor, date, description, Jsonb(lines))).fetchone()
        if row is None or str(row[0]) != draft_id or row[1] != 1:
            raise PermissionDenied
        # The reviewed AFTER trigger must append audit in this transaction.
        return draft_id


def list_for_editor(request):
    with _write_transaction(request) as (connection, _actor, company):
        _check_account_scope(connection, company)
        accounts = connection.execute(
            'SELECT id,code,name FROM ledger.accounts WHERE company_id=%s AND active=1 ORDER BY code LIMIT 501',
            (company,)).fetchall()
        if len(accounts) > 500 or any(len(row) != 3 or any(not isinstance(value, str) or not value for value in row) for row in accounts):
            raise PermissionDenied
        drafts = connection.execute(
            'SELECT id,date_text,description,revision FROM lajur_identity.django_runtime_manualjournaldraft '
            'WHERE company_id=%s AND archived_at IS NULL ORDER BY updated_at DESC LIMIT 100',
            (company,)).fetchall()
        return accounts, drafts


def open_for_editor(request, draft_id):
    try:
        draft_id = str(UUID(str(draft_id)))
    except (ValueError, TypeError, AttributeError):
        raise PermissionDenied from None
    with _write_transaction(request) as (connection, _actor, company):
        row = connection.execute(
            'SELECT id,date_text,description,lines,revision,updated_at,archived_at '
            'FROM lajur_identity.django_runtime_manualjournaldraft WHERE company_id=%s AND id=%s',
            (company, draft_id)).fetchone()
        if row is None:
            raise PermissionDenied
        return row
