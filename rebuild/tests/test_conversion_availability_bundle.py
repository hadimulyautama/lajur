import hashlib
import sys
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
sys.path.insert(0, str(TOOLS))
import conversion_availability_bundle as bundle

class ReadExtensionBundleTest(unittest.TestCase):
    def test_reviewed_source_and_runtime_seal_agree(self):
        self.assertEqual(hashlib.sha256(bundle.SOURCE.read_bytes()).hexdigest(), bundle.SOURCE_SHA)
        dao = bundle.ROOT / 'backend/src/persistence/dao/conversion_availability.rs'
        self.assertIn(bundle.REGISTRY_SHA, dao.read_text())

    def test_atomic_compatible_idempotent_extension(self):
        sql = bundle.migration()
        self.assertEqual(sql.count('BEGIN;'), 1)
        self.assertEqual(sql.count('COMMIT;'), 1)
        self.assertIn('read_extension_before', sql)
        self.assertIn('read_extension_after', sql)
        self.assertIn('Incomplete conversion read extension', sql)
        self.assertIn('\\if :install_read_extension', sql)
        self.assertNotIn('INSERT INTO lajur.migrasi_modul', sql)
        self.assertNotIn('CREATE OR REPLACE', sql)
        self.assertIn('pg_advisory_xact_lock(714602983771::bigint)', sql)

if __name__ == '__main__':
    unittest.main()
