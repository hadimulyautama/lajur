"""Offline guard tests; PostgreSQL install/restore/lock QA is a separate gate."""
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import migrasi_indeks_buku_besar as target


class SourceGuards(unittest.TestCase):
    def fixture(self, root):
        (root / 'migrations').mkdir()
        for n in range(4, 32):
            (root / 'migrations' / f'{n:04}_fixture.sql').write_text(f'-- source{n}\n')

    def test_all_prior_sources_hashed_in_version_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            with patch.object(target, 'ROOT', root):
                rows = target.prior_migrations()
            self.assertEqual([v for v, _ in rows], [f'{n:04}_fixture' for n in range(4, 32)])
            self.assertEqual(rows[0][1], hashlib.sha256(b'-- source4\n').hexdigest())

    def test_gap_stops_before_rendering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            (root / 'migrations/0010_fixture.sql').unlink()
            with patch.object(target, 'ROOT', root), self.assertRaises(ValueError):
                target.prior_migrations()

    def test_duplicate_number_cannot_substitute_a_missing_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            (root / 'migrations/0010_fixture.sql').unlink()
            (root / 'migrations/0011_duplicate.sql').write_text('-- duplicate\n')
            with patch.object(target, 'ROOT', root), self.assertRaises(ValueError):
                target.prior_migrations()

    def test_unpinned_catalog_cannot_generate_apply_script(self):
        with patch.object(target, 'EXPECTED_BASE', '0' * 64), self.assertRaises(ValueError):
            target.migration()

    def test_invalid_pin_stops_before_sql_interpolation(self):
        for value in ['1' * 63, 'A' * 64, "'" * 64, 'z' * 64]:
            with self.subTest(value=value), patch.object(target, 'EXPECTED_BASE', value), self.assertRaises(ValueError):
                target.validated_pin()


if __name__ == '__main__':
    unittest.main()
