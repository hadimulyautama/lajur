import unittest
from app.konfigurasi import database


class ConfigTest(unittest.TestCase):
    def setUp(self):
        self.values = dict(LAJUR_DB_HOST='contoh.railway.internal', LAJUR_DB_NAME='lajur_demo',
                           LAJUR_DB_USER='lajur_web', LAJUR_DB_PASSWORD='synthetic', LAJUR_DB_CA='/tmp/ca.pem')

    def test_konfigurasi_privat(self):
        value = database(self.values)
        self.assertEqual(value.host, 'contoh.railway.internal')
        self.assertNotIn('synthetic', repr(value))

    def test_target_tidak_aman_ditolak(self):
        for key, value in [('LAJUR_DB_HOST', 'example.com'), ('LAJUR_DB_USER', 'postgres'),
                           ('LAJUR_DB_NAME', 'postgres'), ('LAJUR_DB_CA', 'relative.pem'),
                           ('LAJUR_DB_PASSWORD', '')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                database({**self.values, key: value})
