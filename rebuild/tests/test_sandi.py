import unittest
from app.sandi import buat, cocok


class SandiTest(unittest.TestCase):
    def test_password_dihash_dan_diperiksa(self):
        encoded = buat('contoh-password-aman')
        self.assertNotIn('contoh-password-aman', encoded)
        self.assertTrue(cocok('contoh-password-aman', encoded))
        self.assertFalse(cocok('salah', encoded))

    def test_hash_invalid_dan_password_pendek_ditolak(self):
        self.assertFalse(cocok('contoh', 'invalid'))
        with self.assertRaises(ValueError): buat('short')
