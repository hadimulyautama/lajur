"""Seed only a disposable test cluster; never imported by the web runtime."""
from uuid import UUID


def populate(connection, company_a, company_b):
    companies = [str(UUID(str(company_a))), str(UUID(str(company_b)))]
    if companies[0] == companies[1]:
        raise ValueError('fixture companies must differ')
    state = connection.execute(
        "SELECT current_database(),current_user,pg_catalog.inet_server_addr() IS NULL,"
        "pg_catalog.current_setting('listen_addresses'),pg_catalog.current_setting('server_version_num')"
    ).fetchone()
    if tuple(state or ()) != ('lajur_draft_fixture', 'lajur_fixture_admin', True, '127.0.0.1', '180007'):
        raise ValueError('fixture target unavailable')
    if connection.execute('SELECT count(*) FROM ledger.accounts').fetchone() != (0,):
        raise ValueError('fixture accounts not empty')
    rows = [(company, prefix + account, code, name, kind, 'fixture')
            for company, prefix in zip(companies, ('a-', 'b-'))
            for account, code, name, kind in (
                ('cash', '100', 'Kas Contoh', 'asset'),
                ('expense', '500', 'Beban Contoh', 'expense'))]
    with connection.cursor() as cursor:
        cursor.executemany('INSERT INTO ledger.accounts(company_id,id,code,name,kind,created_at) '
                           'VALUES (%s,%s,%s,%s,%s,%s)', rows)
    if connection.execute('SELECT count(*) FROM ledger.accounts').fetchone() != (4,):
        raise ValueError('fixture account creation incomplete')


def verify_isolation(connection_a, connection_b, company_a, company_b):
    companies = [str(UUID(str(company_a))), str(UUID(str(company_b)))]
    if companies[0] == companies[1]:
        raise ValueError('fixture companies must differ')
    for connection, own, other, prefix in (
        (connection_a, companies[0], companies[1], 'a-'),
        (connection_b, companies[1], companies[0], 'b-'),
    ):
        state = connection.execute(
            "SELECT current_database(),current_user,pg_catalog.host(pg_catalog.inet_server_addr()),"
            "pg_catalog.current_setting('listen_addresses'),pg_catalog.current_setting('server_version_num'),"
            "(SELECT ssl FROM pg_catalog.pg_stat_ssl WHERE pid=pg_catalog.pg_backend_pid())"
        ).fetchone()
        expected_role = 'lajur_fixture_a' if prefix == 'a-' else 'lajur_fixture_b'
        if tuple(state or ()) != ('lajur_draft_fixture', expected_role, '127.0.0.1', '127.0.0.1', '180007', True):
            raise ValueError('fixture role unavailable')
        own_rows = connection.execute('SELECT id FROM ledger.accounts WHERE company_id=%s ORDER BY id', (own,)).fetchall()
        other_rows = connection.execute('SELECT id FROM ledger.accounts WHERE company_id=%s', (other,)).fetchall()
        if {row[0] for row in own_rows} != {prefix + 'cash', prefix + 'expense', 'shared-cash', 'shared-expense'} or other_rows:
            raise AssertionError('fixture account isolation failed')
