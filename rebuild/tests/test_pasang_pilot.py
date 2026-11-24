import unittest
from unittest.mock import patch
from types import SimpleNamespace
from app.pasang_pilot import inputs, install, main, socket_inputs, verify_socket, PROJECT, ENVIRONMENT, SERVICE, PGDATA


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
        with patch.dict('os.environ', {}, clear=True), self.assertRaises(ValueError): main()

    def test_tls_required_before_sql(self):
        conn = Connection(False, None)
        with self.assertRaises(ValueError): install(conn, ['a','b','c','d','e'], b'one', b'two')
        self.assertEqual(conn.calls, [])

    def test_runtime_scope_rejects_wrong_volume_or_service(self):
        env = dict(RAILWAY_PROJECT_ID=PROJECT, RAILWAY_ENVIRONMENT_ID=ENVIRONMENT,
                   RAILWAY_SERVICE_ID=SERVICE, RAILWAY_VOLUME_MOUNT_PATH='/var/lib/postgresql',
                   RAILWAY_VOLUME_NAME='lajur-postgres-beta-volume', RAILWAY_DEPLOYMENT_ID='synthetic',
                   LAJUR_PILOT_ACTION='install-synthetic')
        for index, name in enumerate(('IDENTITY_PASSWORD','A_ROLE_PASSWORD','B_ROLE_PASSWORD','A_LOGIN_PASSWORD','B_LOGIN_PASSWORD')):
            env['LAJUR_PILOT_'+name] = str(index)+'x'*24
        self.assertEqual(len(socket_inputs(env)), 5)
        for key in ('RAILWAY_SERVICE_ID', 'RAILWAY_VOLUME_MOUNT_PATH', 'RAILWAY_VOLUME_NAME'):
            bad = dict(env); bad[key] = 'different'
            with self.assertRaises(ValueError): socket_inputs(bad)

    def test_socket_target_rejects_wrong_path_or_network(self):
        row = ('postgres', 'postgres', '180007', PGDATA, '', True, True)
        verify_socket(Connection(False, row), 'postgres')
        for index, bad in ((3, '/tmp/wrong'), (4, '*'), (5, False)):
            changed = list(row); changed[index] = bad
            with self.assertRaises(ValueError): verify_socket(Connection(False, tuple(changed)), 'postgres')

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
