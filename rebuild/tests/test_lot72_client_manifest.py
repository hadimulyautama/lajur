"""QA manifest-path boundary; fake metadata only, no DB/docker invocation."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tests/supplier_money71'))
from lot72_client import Client


class Manifest(unittest.TestCase):
    def test_path_outside_approved_qa_folder_is_rejected_before_any_process(self):
        with patch('lot72_client.subprocess.check_output',side_effect=AssertionError('No process')):
            with self.assertRaisesRegex(ValueError,'approved synthetic QA folder'):
                Client(ROOT/'outside.json')

    def test_nested_and_nonjson_paths_are_rejected(self):
        folder=ROOT/'docs/qa/paket-pemasok-lot71'
        with patch('lot72_client.subprocess.check_output',side_effect=AssertionError('No process')):
            for path in (folder/'nested/test.json',folder/'test.txt'):
                with self.subTest(path=path),self.assertRaises(ValueError):Client(path)

    def check_manifest(self,path,expected):
        module=['0072_lot_fisik','a'*64]
        manifest=dict(status='PASS_SYNTHETIC72_BACKUP_RESTORE_INSTALL',module=module,
            container='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5',database='lajur_lot72_test')
        identity=dict(database=manifest['database'],module=module[1],session='lajur_pilot_a',effective='lajur_pilot_a',tls=True)
        with patch.object(Path,'read_text',autospec=True,return_value=json.dumps(manifest))as read,patch('lot72_client.subprocess.check_output',side_effect=[b'none',b'{}']),patch.object(Client,'sql',return_value=identity):
            client=Client(path)
            self.assertEqual(client.manifest,manifest)
            self.assertEqual(read.call_args.args,(expected.resolve(),))
            self.assertEqual(client.identity,identity)
        # The fake manifest is used only in this test; actual Client enforces
        # an exact existing isolated host and genuine TLS identity.
        self.assertEqual(expected.parent,(ROOT/'docs/qa/paket-pemasok-lot71').resolve())

    def test_default_constructor_retains_current_manifest(self):
        self.check_manifest(None,ROOT/'docs/qa/paket-pemasok-lot71/LOT72-FIXTURE-CURRENT.json')

    def test_explicit_manifest_can_select_only_sibling_avg_fixture(self):
        path=ROOT/'docs/qa/paket-pemasok-lot71/LOT72-AVG-FIXTURE-6c41cdbdb4f3.json'
        self.check_manifest(path,path)


if __name__=='__main__':unittest.main()
