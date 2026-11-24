"""Offline refusal/ordering tests; no certificates or Railway data are used."""
import base64,hashlib,unittest
from types import SimpleNamespace
from unittest.mock import patch
import dedicated_tls_materializer as tls

CERT=b'-----BEGIN CERTIFICATE-----\nYQ==\n-----END CERTIFICATE-----\n'
KEY=b'-----BEGIN PRIVATE KEY-----\nYg==\n-----END PRIVATE KEY-----\n'
def inputs():
 return {'LAJUR_PG_TLS_SERVER_CERT_B64':base64.b64encode(CERT).decode(),
         'LAJUR_PG_TLS_SERVER_KEY_B64':base64.b64encode(KEY).decode(),
         'LAJUR_PG_TLS_CA_B64':base64.b64encode(CERT).decode()}

class Tests(unittest.TestCase):
 def test_pem_rejects_secret_in_public_cert(self):
  with self.assertRaises(ValueError):tls._pem(CERT+KEY,'cert')
  with self.assertRaises(ValueError):tls._pem(b'broken','key')
  self.assertEqual(tls._pem(KEY,'key'),KEY)
 def test_nonroot_does_not_access_receipt_or_volume(self):
  with patch.object(tls.os,'geteuid',return_value=99),patch.object(tls.binding,'load') as load:
   with self.assertRaises(ValueError):tls.materialize(inputs())
   load.assert_not_called()
 def test_target_verification_precedes_staging(self):
  target=SimpleNamespace(host='fixture-beta.railway.internal',ca_sha256=hashlib.sha256(CERT).hexdigest())
  account=SimpleNamespace(pw_uid=999,pw_gid=999)
  events=[]
  def verify(*args):events.append('verify');return account
  def stage(*args):events.append('stage');args[-1]()
  with patch.object(tls.os,'geteuid',return_value=0),patch.object(tls.binding,'load',return_value=target),patch.object(tls,'_check_local_target',side_effect=verify),patch.object(tls,'_stage_publish',side_effect=stage):
   tls.materialize(inputs())
  self.assertEqual(events,['verify','stage','verify'])
 def test_bad_target_refuses_before_staging(self):
  with patch.object(tls.os,'geteuid',return_value=0),patch.object(tls.binding,'load',side_effect=ValueError),patch.object(tls,'_stage_publish') as stage:
   with self.assertRaises(ValueError):tls.materialize(inputs())
   stage.assert_not_called()
 def test_invalid_secret_is_not_in_error(self):
  values=inputs();values['LAJUR_PG_TLS_SERVER_KEY_B64']=base64.b64encode(b'synthetic-private-secret').decode()
  with patch.object(tls.os,'geteuid',return_value=0),patch.object(tls.binding,'load',return_value=object()):
   with self.assertRaises(ValueError) as error:tls.materialize(values)
  self.assertNotIn('synthetic-private-secret',str(error.exception))
if __name__=='__main__':unittest.main()
