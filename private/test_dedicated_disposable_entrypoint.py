"""Offline dispatch checks; no real PostgreSQL or Railway."""
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch
import unittest
import dedicated_disposable_entrypoint as subject
import disposable_installer,disposable_allocate,disposable_binding,disposable_target,private_preflight

class Tests(unittest.TestCase):
    def test_unavailable_anchor_denies_before_installer(self):
        with patch.object(subject.dedicated_install_context,'open_context',side_effect=ValueError),patch.object(disposable_installer,'run') as engine:
            for action in ('allocate','migrate','authority','seed'):
                with self.assertRaises(ValueError):subject.run(action,{})
            engine.assert_not_called()

    def test_four_phases_forward_explicit_verified_context(self):
        context=SimpleNamespace(target=SimpleNamespace(receipt=b'synthetic signed receipt'))
        values={'fixture':'only'}
        with patch.object(subject.dedicated_install_context,'open_context',side_effect=lambda _:nullcontext(context)) as load,patch.object(disposable_installer,'run') as engine:
            for action in ('allocate','migrate','authority','seed'):
                subject.run(action,values)
                engine.assert_called_with(action,context.target.receipt,values,context)
            self.assertEqual(load.call_count,4)

    def test_original_installer_denies_unconfigured_release(self):
        with self.assertRaises(ValueError):disposable_allocate._check_install_approval(b'synthetic')
        self.assertIsNone(disposable_allocate.APPROVED_INSTALL_RECEIPT_SHA256)
        self.assertIsNone(disposable_binding.TRUSTED_RECEIPT_SHA256)
        self.assertIsNone(disposable_target.PROJECT)

    def test_fixture_only_host_guard_is_unchanged(self):
        r=SimpleNamespace(target=SimpleNamespace(host='beta.railway.internal',port=5432,database='lajur_pilot_qa',ca_sha256='a'*64),identity_role='lajur_identity_web',bindings=())
        with patch.object(private_preflight,'HOST','beta.railway.internal'),patch.object(private_preflight,'CA_SHA256','a'*64):
            with self.assertRaises(ValueError):private_preflight._roles(r)

    def test_invalid_action_denied_before_loading_anchor(self):
        with patch.object(subject.dedicated_install_context,'open_context') as load:
            with self.assertRaises(ValueError):subject.run('unknown',{})
            load.assert_not_called()

if __name__=='__main__':unittest.main()
