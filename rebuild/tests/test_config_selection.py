import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]

class ConfigSelectionTest(unittest.TestCase):
    def test_postgres_service_uses_its_own_image_and_launcher(self):
        web = json.loads((ROOT / 'railway.json').read_text())
        db = json.loads((ROOT / 'rebuild/railway-pg.json').read_text())
        self.assertEqual(web['build']['dockerfilePath'], 'rebuild/Dockerfile')
        self.assertEqual(db['build']['dockerfilePath'], 'rebuild/Dockerfile.pg-runtime')
        self.assertEqual(db['deploy']['startCommand'], '/usr/local/bin/lajur-pg-start')
        self.assertIn('COPY rebuild/pg-start.sh /usr/local/bin/lajur-pg-start', (ROOT / 'rebuild/Dockerfile.pg-runtime').read_text())
        self.assertNotIn('/usr/local/bin/lajur-pg-start', (ROOT / 'rebuild/Dockerfile').read_text())

if __name__ == '__main__':
    unittest.main()
