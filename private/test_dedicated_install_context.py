"""Offline scope tests; no database, real signer, or platform access."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import dedicated_install_context as scope
import allocate_qa


def make():
    target=SimpleNamespace(host='beta.railway.internal',ca_sha256='a'*64,receipt=b'synthetic')
    registry=SimpleNamespace(target=SimpleNamespace(host=target.host,ca_sha256=target.ca_sha256,port=5432,database='lajur_pilot_qa'),identity_role='lajur_identity_web',reader_bindings=(),bindings=(SimpleNamespace(actor='a',company='A',role='lajur_tenant_a'),SimpleNamespace(actor='b',company='B',role='lajur_tenant_b')))
    return target,registry,scope.DedicatedContext(target,registry,{})

class Tests(unittest.TestCase):
    def test_explicit_scope_limits_roles_to_bound_target(self):
        target,registry,context=make()
        with patch.object(scope,'load',return_value=target),patch.object(scope,'validate_registry'),patch.object(scope,'validate_target'):
            self.assertEqual(scope.roles(registry,context),('lajur_identity_web','lajur_tenant_a','lajur_tenant_b'))
            self.assertEqual(len(allocate_qa._specs(registry,context)),8)
            for key,value in [('host','wrong.railway.internal'),('ca_sha256','b'*64),('database','wrong')]:
                old=getattr(registry.target,key);setattr(registry.target,key,value)
                with self.subTest(key=key),self.assertRaises(ValueError):scope.roles(registry,context)
                setattr(registry.target,key,old)
            with self.assertRaises(ValueError):scope.roles(make()[1],context)

    def test_changed_receipt_or_untrusted_context_fails(self):
        target,registry,context=make()
        with patch.object(scope,'load',return_value=target):
            with self.assertRaises(ValueError):context.recheck(b'other')
        with self.assertRaises(ValueError):scope.roles(registry,object())
        with patch.object(scope,'load',return_value=SimpleNamespace(receipt=b'other')):
            with self.assertRaises(ValueError):context.recheck(target.receipt)

    def test_duplicate_actor_company_role_and_reader_are_denied(self):
        for mutation in ('actor','company','role','reader'):
            target,registry,context=make()
            if mutation=='actor':registry.bindings[1].actor='a'
            if mutation=='company':registry.bindings[1].company='A'
            if mutation=='role':registry.bindings[1].role='lajur_tenant_a'
            if mutation=='reader':registry.reader_bindings=('unexpected',)
            with self.subTest(mutation=mutation),patch.object(scope,'load',return_value=target),patch.object(scope,'validate_registry'),patch.object(scope,'validate_target'),self.assertRaises(ValueError):
                scope.roles(registry,context)

if __name__=='__main__':unittest.main()
