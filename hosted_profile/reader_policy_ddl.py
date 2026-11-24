"""Review-only reader DDL factory. The web runtime never executes it.

A separate verified installer must prove an isolated target, fresh NOLOGIN
function owners, nonmember LOGIN reader roles, exact signed bindings, and no
pre-existing conflicting policy before applying any returned statement.
"""
import hashlib
import re
from psycopg import sql

_ROLE=re.compile(r'[a-z_][a-z0-9_]{0,62}\Z')
_TABLES=('accounts','journal_entries','journal_lines')


def candidate_reader_policy(role):
    if type(role) is not str or not _ROLE.fullmatch(role) or role in {'public','postgres','root'} or role.startswith('pg_'):
        raise ValueError('reader role unavailable')
    suffix=hashlib.sha256(role.encode('ascii')).hexdigest()[:20]
    identifier=sql.Identifier(role)
    statements=[
        sql.SQL('GRANT USAGE ON SCHEMA ledger,lajur_private,lajur_identity TO {}').format(identifier),
        sql.SQL('GRANT EXECUTE ON FUNCTION lajur_private.current_actor(),lajur_private.current_company(),lajur_identity.lock_draft_authority() TO {}').format(identifier),
        sql.SQL('GRANT SELECT ON ledger.accounts,ledger.journal_entries,ledger.journal_lines TO {}').format(identifier),
    ]
    for table in _TABLES:
        policy=sql.Identifier('reader_scope_'+suffix)
        statements.append(sql.SQL('CREATE POLICY {} ON {} FOR SELECT TO {} USING (company_id=lajur_private.current_company())').format(policy,sql.Identifier('ledger',table),identifier))
    return tuple(statements)
