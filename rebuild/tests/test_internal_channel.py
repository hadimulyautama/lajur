"""Public synthetic signing vector. No network, session or database."""
import base64,json,sys,unittest
from pathlib import Path
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.internal_channel import Producer,ServerIdentity,ident,BODY_LIMIT
ROOT=Path(__file__).resolve().parents[2]
class InternalChannel(unittest.TestCase):
 def setUp(self):
  self.vector=json.loads((ROOT/'backend/tests/fixtures/internal-v1.json').read_text())
  e=self.vector['envelope']
  self.identity=ServerIdentity(e['actor'],e['company'],e['principal'],e['principal_oid'],e['exp_ms'])
  self.producer=Producer(bytes.fromhex(self.vector['public_test_key_hex']),e['boot_id'])
 def sign(self,**changed):
  e=self.vector['envelope'];args=dict(identity=self.identity,method=e['method'],target=self.vector['target_origin_form'],body=bytes.fromhex(self.vector['raw_body_hex']),content_type=e['content_type'],request_id=e['request_id'],now_ms=e['iat_ms'],nonce=e['nonce']);args.update(changed)
  return self.producer.sign(**args)
 def test_public_utf8_and_encoded_query_vector_matches_exactly(self):
  self.assertEqual(self.sign(),self.vector['authorization'])
 def test_signature_binds_raw_query_order_and_body_bytes(self):
  original=self.sign()
  for changed in [dict(target='/api/penerimaan-po/v1/preview?q=+'),dict(body=b'{"contoh":"uji"}'),dict(target='/api/penerimaan-po/v1/preview?x=1&q=%2B')]:
   self.assertNotEqual(self.sign(**changed),original)
 def test_bad_method_target_body_and_identity_are_rejected(self):
  for args in [dict(method='DELETE'),dict(target='https://example.invalid'),dict(target='//evil'),dict(target='/path?'),dict(target='/path#x'),dict(body=b'x'*(BODY_LIMIT+1)),dict(content_type='text/plain'),dict(identity=replace(self.identity,principal='postgres')),dict(identity=replace(self.identity,principal='lajur_automation_executor'))]:
   with self.subTest(args=list(args)),self.assertRaises(ValueError):self.sign(**args)
 def test_get_has_empty_body_and_content_type(self):
  token=self.sign(method='GET',target='/api/v1/purchasing/receiving/orders',body=b'',content_type='')
  self.assertTrue(token.startswith('LajurInternal v1.'))
  with self.assertRaises(ValueError):self.sign(method='GET')
 def test_session_expiry_caps_internal_token_and_expired_session_cannot_sign(self):
  now=self.vector['envelope']['iat_ms']
  token=self.sign(identity=replace(self.identity,session_expires_ms=now+5))
  payload=token.split('.')[1];claims=json.loads(base64.urlsafe_b64decode(payload+'='*((-len(payload))%4)))
  self.assertEqual(claims['exp_ms'],now+5)
  with self.assertRaises(ValueError):self.sign(identity=replace(self.identity,session_expires_ms=now))
 def test_key_and_invalid_identifiers_never_enter_logs_or_tokens(self):
  self.assertEqual(repr(self.producer),'<LajurInternalProducer redacted>')
  for value in ['00000000-0000-0000-0000-000000000000','BAD','aaaaaaaa-AAAA-4aaa-8aaa-aaaaaaaaaaaa']:
   with self.subTest(value=value),self.assertRaises(ValueError):ident(value)
