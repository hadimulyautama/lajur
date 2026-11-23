"""Disposable fixture-only probes; no grants or schema changes."""
from psycopg import errors,sql

TABLES=('accounts','journal_entries','journal_lines')

def check_readers(reader_a,reader_b,company_a,company_b):
    for connection,other in ((reader_a,str(company_b)),(reader_b,str(company_a))):
        for name in TABLES:
            ident=sql.Identifier('ledger',name)
            if connection.execute(sql.SQL('SELECT count(*) FROM {} WHERE company_id=%s').format(ident),(other,)).fetchone()!=(0,):
                raise AssertionError('reader cross-tenant isolation unavailable')
            for statement in ('INSERT INTO {} DEFAULT VALUES','UPDATE {} SET company_id=company_id WHERE false','DELETE FROM {} WHERE false'):
                try:connection.execute(sql.SQL(statement).format(ident))
                except errors.InsufficientPrivilege:pass
                else:raise AssertionError('reader write denial unavailable')
