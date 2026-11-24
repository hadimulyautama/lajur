import os
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from fastapi.testclient import TestClient
from app.main import app


class HealthTest(unittest.TestCase):
    def test_no_database_fails_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            response = TestClient(app).get('/health')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.text, 'Belum siap')

    def test_no_posting_route_is_exposed(self):
        with patch.dict(os.environ, {'LAJUR_PUBLIC_HOST':'contoh.up.railway.app','LAJUR_CSRF_SECRET':'x'*32}, clear=True):
            response = TestClient(app, base_url='https://contoh.up.railway.app').post('/jurnal')
        self.assertEqual(response.status_code, 404)

    def test_login_cookie_secure_and_cross_origin_denied(self):
        with patch.dict(os.environ, {'LAJUR_PUBLIC_HOST':'contoh.up.railway.app','LAJUR_CSRF_SECRET':'x'*32}, clear=True):
            client = TestClient(app, base_url='https://contoh.up.railway.app')
            page = client.get('/login')
            self.assertEqual(page.status_code, 200)
            self.assertIn('Secure', page.headers['set-cookie'])
            token = client.cookies.get('lajur_login_csrf')
            response = client.post('/login', headers={'Origin':'https://evil.example'}, data={'email':'demo@example.invalid','password':'not-a-real-password','csrf':token})
            self.assertEqual(response.status_code, 403)

    def test_tls_is_required_for_database_health(self):
        values = dict(LAJUR_DB_HOST='contoh.railway.internal', LAJUR_DB_NAME='lajur_demo',
                      LAJUR_DB_USER='lajur_web', LAJUR_DB_PASSWORD='synthetic', LAJUR_DB_CA='/tmp/ca.pem',
                      LAJUR_PUBLIC_HOST='contoh.up.railway.app', LAJUR_CSRF_SECRET='x'*32)
        conn = SimpleNamespace(pgconn=SimpleNamespace(ssl_in_use=True))
        conn.execute = lambda _: SimpleNamespace(fetchone=lambda: (True, True, True, True, True, 'lajur_demo', 'lajur_web'))
        class Resource:
            def __enter__(self): return conn
            def __exit__(self, *args): return None
        with patch.dict(os.environ, values, clear=True), patch('app.main.psycopg.connect', return_value=Resource()) as connect:
            self.assertEqual(TestClient(app).get('/health').status_code, 200)
            self.assertEqual(connect.call_args.kwargs['sslmode'], 'verify-full')
            conn.pgconn.ssl_in_use = False
            self.assertEqual(TestClient(app).get('/health').status_code, 503)
