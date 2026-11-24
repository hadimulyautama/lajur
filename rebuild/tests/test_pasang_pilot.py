import unittest
from types import SimpleNamespace
from app.pasang_pilot import inputs, install, main


class Connection:
    def __init__(self, tls, row):
        self.pgconn = SimpleNamespace(ssl_in_use=tls)
        self.row = row
        self.calls = []
    def transaction(self):
        return self
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def execute(self, query, *args):
        self.calls.append(query)
        return SimpleNamespace(fetchone=lambda: self.row)


class InstallerTests(unittest.TestCase):
    def test_executable_fails_closed_without_platform_binding(self):
        with self.assertRaises(SystemExit): main()

    def test_tls_required_before_sql(self):
        conn = Connection(False, None)
        with self.assertRaises(ValueError): install(conn, ['a','b','c','d','e'], b'one', b'two')
        self.assertEqual(conn.calls, [])

    def test_wrong_database_stops_before_writes(self):
        conn = Connection(True, ('postgres', '180007', True))
        with self.assertRaises(ValueError): install(conn, ['a','b','c','d','e'], b'one', b'two')
        self.assertEqual(len(conn.calls), 2)
        self.assertTrue(all('CREATE ' not in q and 'GRANT ' not in q for q in conn.calls))

    def test_nonempty_target_stops_before_writes(self):
        conn = Connection(True, None)
        responses = iter([None, ('lajur_beta_pilot', '180007', True),
                          (False, False, True, False, False, False)])
        def execute(query, *args):
            conn.calls.append(query)
            value = next(responses)
            return SimpleNamespace(fetchone=lambda: value)
        conn.execute = execute
        with self.assertRaises(ValueError): install(conn, ['a','b','c','d','e'], b'one', b'two')
        self.assertEqual(len(conn.calls), 3)

    def test_missing_or_reused_secrets_rejected(self):
        env = dict(LAJUR_DB_HOST='fixture.railway.internal', LAJUR_DB_NAME='lajur_beta_pilot',
                   LAJUR_DB_USER='installer', LAJUR_DB_PASSWORD='example', LAJUR_DB_CA='/tmp/ca')
        with self.assertRaises(ValueError): inputs(env)
        for name in ('IDENTITY_PASSWORD','A_ROLE_PASSWORD','B_ROLE_PASSWORD','A_LOGIN_PASSWORD','B_LOGIN_PASSWORD'):
            env['LAJUR_PILOT_'+name] = 'x'*24
        with self.assertRaises(ValueError): inputs(env)

if __name__ == '__main__': unittest.main()
