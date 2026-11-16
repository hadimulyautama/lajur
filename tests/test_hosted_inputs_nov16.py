"""Pure synthetic input validation; no settings imports or connections."""
import unittest
from django_runtime.hosted_inputs_nov16 import parse_inputs


class HostedInputsTest(unittest.TestCase):
    def test_private_input_and_incomplete_input(self):
        values = {'LAJUR_HOSTED_HOST': 'synthetic.example.test',
                  'LAJUR_HOSTED_ORIGIN': 'https://synthetic.example.test',
                  'LAJUR_HOSTED_DATABASE_HOST': 'ledger.railway.internal',
                  'LAJUR_HOSTED_DATABASE_PORT': '5432',
                  'LAJUR_HOSTED_DATABASE_NAME': 'fixture_db',
                  'LAJUR_HOSTED_DATABASE_USER': 'fixture_user',
                  'LAJUR_HOSTED_WORKER': 'off',
                  'LAJUR_HOSTED_SECRET_KEY': 'SYNTHETIC-KEY-' * 5,
                  'LAJUR_HOSTED_DATABASE_PASSWORD': 'SYNTHETIC-PASSWORD'}
        result = parse_inputs(values)
        self.assertEqual((result.host, result.database_host, result.database_port, result.worker_enabled),
                         ('synthetic.example.test', 'ledger.railway.internal', 5432, False))
        self.assertNotIn(values['LAJUR_HOSTED_SECRET_KEY'], repr(result))
        self.assertNotIn(values['LAJUR_HOSTED_DATABASE_PASSWORD'], repr(result))
        class Observe(dict):
            requested_secrets = False
            def get(self, key, default=None):
                if key in ('LAJUR_HOSTED_SECRET_KEY', 'LAJUR_HOSTED_DATABASE_PASSWORD'):
                    self.requested_secrets = True
                return super().get(key, default)
        incomplete = Observe(values, LAJUR_HOSTED_HOST='')
        with self.assertRaisesRegex(ValueError, '^Hosted host configuration invalid$'):
            parse_inputs(incomplete)
        self.assertFalse(incomplete.requested_secrets)
        invalid = (
            ('LAJUR_HOSTED_ORIGIN', '', 'Hosted origin configuration invalid'),
            ('LAJUR_HOSTED_ORIGIN', 'http://synthetic.example.test', 'Hosted origin configuration invalid'),
            ('LAJUR_HOSTED_DATABASE_HOST', 'ledger.example.test', 'Private database host configuration invalid'),
            ('LAJUR_HOSTED_DATABASE_PORT', '0', 'Private database port configuration invalid'),
            ('LAJUR_HOSTED_WORKER', 'on', 'Worker must remain off'),
            ('LAJUR_HOSTED_SECRET_KEY', '', 'Hosted secret configuration incomplete'),
            ('LAJUR_HOSTED_DATABASE_PASSWORD', '', 'Hosted secret configuration incomplete'),
        )
        for key, value, message in invalid:
            with self.subTest(key=key, value=value):
                with self.assertRaises(ValueError) as caught:
                    parse_inputs({**values, key: value})
                self.assertEqual(str(caught.exception), message)
