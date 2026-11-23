"""Real signatures with throwaway keys; no PostgreSQL and no deployment proof."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from uuid import uuid4

from operator_registry import load_signed_registry


def digest(value):
    return hashlib.sha256(value).hexdigest()


class SignedRegistryTests(unittest.TestCase):
    def test_signed_binding_and_tampering(self):
        with tempfile.TemporaryDirectory(prefix='lajur-registry-test-') as root:
            base = Path(root)
            config, secrets = base / 'config', base / 'secrets'
            config.mkdir(mode=0o700)
            secrets.mkdir(mode=0o700)
            private, public = base / 'fixture-private.pem', config / 'signer.pem'
            quiet = dict(check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20)
            subprocess.run(['/usr/bin/openssl','genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:2048','-out',str(private)], **quiet)
            subprocess.run(['/usr/bin/openssl','pkey','-in',str(private),'-pubout','-out',str(public)], **quiet)
            (config / 'ca.pem').write_bytes(b'fixture-ca-only')
            password = secrets / 'ledger-0.secret'
            password.write_bytes(b'fixture-secret-only')
            password.chmod(0o600)
            actor, company = str(uuid4()), str(uuid4())
            now = int(time.time())
            payload = {'version':1, 'purpose':'lajur-manual-pilot-registry', 'target_id':str(uuid4()), 'generation':1,
                'host':'identity.railway.internal', 'port':5432, 'database':'fixture_identity',
                'ca_sha256':digest((config / 'ca.pem').read_bytes()), 'identity_role':'fixture_identity_web',
                'public_host':'lajur.example.test', 'ingress_profile':'canonical-browser-v1',
                'bindings':[{'actor':actor, 'company':company, 'role':'fixture_company_a'}],
                'issued_at':now-1, 'expires_at':now+600}
            document = config / 'config.json'
            document.write_bytes(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode())
            subprocess.run(['/usr/bin/openssl','dgst','-sha256','-sign',str(private),'-out',str(config/'config.sig'),str(document)], **quiet)
            args = dict(config_root=config, secrets_root=secrets, owner_uid=os.getuid(), service_group=os.getgid(),
                        config_key_sha256=digest(public.read_bytes()), openssl_sha256=digest(Path('/usr/bin/openssl').read_bytes()), now=now)
            result = load_signed_registry(**args)
            self.assertEqual((result.bindings[0].actor,result.bindings[0].company,result.bindings[0].role),
                             (actor,company,'fixture_company_a'))
            self.assertEqual(result.bindings[0].secret(),'fixture-secret-only')
            self.assertNotIn('fixture-secret-only',repr(result))
            with self.assertRaises(ValueError):
                load_signed_registry(**{**args,'config_key_sha256':'0'*64})
            with self.assertRaises(ValueError):
                load_signed_registry(**{**args,'now':now+600})
            document.write_bytes(document.read_bytes().replace(company.encode(),str(uuid4()).encode()))
            with self.assertRaises(ValueError):
                load_signed_registry(**args)

            # Version 1 can never acquire a reader by implication. Version 2
            # signs each purpose explicitly and keeps secrets separate.
            self.assertEqual(result.reader_bindings,())
            (secrets/'ledger-1.secret').write_bytes(b'fixture-reader-only')
            (secrets/'ledger-1.secret').chmod(0o600)
            payload['version']=2
            payload['bindings']=[{'actor':actor,'company':company,'role':'fixture_company_a','capability':'draft_write'},
                                 {'actor':actor,'company':company,'role':'fixture_reader_a','capability':'report_read'}]
            def resign():
                document.write_bytes(json.dumps(payload,sort_keys=True,separators=(',',':')).encode())
                subprocess.run(['/usr/bin/openssl','dgst','-sha256','-sign',str(private),'-out',str(config/'config.sig'),str(document)], **quiet)
            resign(); v2=load_signed_registry(**args)
            self.assertEqual((v2.bindings[0].role,v2.reader_bindings[0].role),('fixture_company_a','fixture_reader_a'))
            self.assertEqual(v2.reader_bindings[0].secret(),'fixture-reader-only')
            (secrets/'ledger-2.secret').write_bytes(b'fixture-reader-two')
            (secrets/'ledger-2.secret').chmod(0o600)
            payload['bindings'].append({'actor':actor,'company':company,'role':'fixture_reader_b','capability':'report_read'});resign()
            with self.assertRaises(ValueError):load_signed_registry(**args)
            payload['bindings'].pop()
            payload['bindings'][1]['capability']='draft_write';resign()
            with self.assertRaises(ValueError):load_signed_registry(**args)
            payload['bindings'][1]['capability']='report_read';payload['bindings'][1]['role']='fixture_company_a';resign()
            with self.assertRaises(ValueError):load_signed_registry(**args)
            payload['bindings'][1]['role']='fixture_reader_a';payload['bindings'][1]['capability']='unknown';resign()
            with self.assertRaises(ValueError):load_signed_registry(**args)
            payload['version']=1;resign()
            with self.assertRaises(ValueError):load_signed_registry(**args)


if __name__ == '__main__':
    unittest.main()
