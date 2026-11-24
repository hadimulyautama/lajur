"""Offline dispatch checks; no real PostgreSQL or Railway."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import disposable_installer
import disposable_target
import disposable_binding
import disposable_allocate
import private_preflight
import dedicated_disposable_entrypoint as subject

class Tests(unittest.TestCase):
    def test_unavailable_anchor_denies_before_any_installer_call(self):
        with patch.object(subject.attestation,'load',side_effect=ValueError),patch.object(disposable_installer,'run') as engine:
            for action in ('allocate','migrate','authority','seed'):
                with self.assertRaises(ValueError):subject.run(action,{})
            engine.assert_not_called()

    def test_four_phases_forward_only_the_verified_receipt(self):
        target=SimpleNamespace(receipt=b'synthetic signed receipt')
        values={'fixture':'only'}
        with patch.object(subject.attestation,'load',return_value=target) as load,patch.object(disposable_installer,'run') as engine:
            for action in ('allocate','migrate','authority','seed'):
                subject.run(action,values)
                engine.assert_called_with(action,target.receipt,values)
            self.assertEqual(load.call_count,4)

    def test_original_installer_denies_unconfigured_release(self):
        target=SimpleNamespace(receipt=b'synthetic signed receipt')
        with patch.object(subject.attestation,'load',return_value=target):
            with self.assertRaises(ValueError):subject.run('allocate',{})
        self.assertIsNone(disposable_allocate.APPROVED_INSTALL_RECEIPT_SHA256)
        self.assertIsNone(disposable_binding.TRUSTED_RECEIPT_SHA256)
        self.assertIsNone(disposable_target.PROJECT)

    def test_fixture_only_host_guard_is_unchanged(self):
        r=SimpleNamespace(target=SimpleNamespace(host='beta.railway.internal',port=5432,database='lajur_pilot_qa',ca_sha256='a'*64),identity_role='lajur_identity_web',bindings=())
        with patch.object(private_preflight,'HOST','beta.railway.internal'),patch.object(private_preflight,'CA_SHA256','a'*64):
            with self.assertRaises(ValueError):private_preflight._roles(r)

    def test_invalid_action_denied_before_loading_anchor(self):
        with patch.object(subject.attestation,'load') as load:
            with self.assertRaises(ValueError):subject.run('unknown',{})
            load.assert_not_called()

if __name__=='__main__':unittest.main()
