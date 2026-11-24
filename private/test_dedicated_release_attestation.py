"""Synthetic input only; no Railway, database, keys or live resources."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import dedicated_release_attestation as a

class TestAttestation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary=tempfile.TemporaryDirectory(prefix='lajur-attestation-test-')
        cls.root=Path(cls.temporary.name)
        def openssl(*args):
            subprocess.run(['/usr/bin/openssl',*args],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15)
        openssl('genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:2048','-out',str(cls.root/'private.pem'))
        openssl('pkey','-in',str(cls.root/'private.pem'),'-pubout','-out',str(cls.root/'signer.pem'))
        cls.anchor=dict(version=1,project='fixture-project',environment='fixture-environment',service='fixture-service',volume_name='fixture-volume',volume_id='fixture-volume-id',image_sha256='a'*64,target_host='fixture-db.railway.internal',ca_sha256='b'*64,signer_sha256=hashlib.sha256((cls.root/'signer.pem').read_bytes()).hexdigest(),config_key_sha256='d'*64,openssl_sha256=hashlib.sha256(Path('/usr/bin/openssl').read_bytes()).hexdigest())
        cls.receipt=dict(version=1,purpose='lajur-disposable-pilot-target-v1',project='fixture-project',environment='fixture-environment',service='fixture-service',deployment='fixture-deployment',volume_name='fixture-volume',volume_id='fixture-volume-id',mount='/var/lib/postgresql',image_sha256='a'*64,public_domains=0,tcp_proxies=0,system_identifier='123456789',issued_at=1000,expires_at=1200)
        cls.env=dict(RAILWAY_PROJECT_ID='fixture-project',RAILWAY_ENVIRONMENT_ID='fixture-environment',RAILWAY_SERVICE_ID='fixture-service',RAILWAY_VOLUME_NAME='fixture-volume',RAILWAY_DEPLOYMENT_ID='fixture-deployment')
        (cls.root/'release.json').write_text(json.dumps(cls.anchor))
        (cls.root/'receipt.json').write_text(json.dumps(cls.receipt))
        openssl('dgst','-sha256','-sign',str(cls.root/'private.pem'),'-out',str(cls.root/'receipt.sig'),str(cls.root/'receipt.json'))

    @classmethod
    def tearDownClass(cls):cls.temporary.cleanup()

    def read_fixture(self,root,name,owner,limit):
        # Real deployment uses deployment_evidence._read with root ownership.
        value=(self.root/name).read_bytes()
        if len(value)>limit:raise ValueError
        return value

    def load(self):
        with patch.object(a,'_read',side_effect=self.read_fixture):return a.load(self.env,now=1100)

    def test_real_signature_and_expected_scope(self):
        value=self.load()
        self.assertEqual(value.deployment,'fixture-deployment')
        self.assertEqual(value.image_sha256,'a'*64)
        self.assertEqual(value.system_identifier,'123456789')

    def test_bad_signature_rejected(self):
        raw=(self.root/'receipt.sig').read_bytes()
        try:
            (self.root/'receipt.sig').write_bytes(raw[:-1]+bytes([raw[-1]^1]))
            with self.assertRaises(ValueError):self.load()
        finally:(self.root/'receipt.sig').write_bytes(raw)

    def test_reject_target_image_deployment_and_scope_changes(self):
        for field,value in [('project','other'),('environment','other'),('service','other'),('volume_id','other'),('volume_name','other'),('image_sha256','c'*64),('deployment','other'),('mount','/wrong'),('public_domains',1),('tcp_proxies',1),('system_identifier','0')]:
            with self.subTest(field=field):
                receipt=dict(self.receipt);receipt[field]=value
                with self.assertRaises(ValueError):a._validate(self.anchor,receipt,self.env,1100)

    def test_reject_expired_and_malformed_anchor(self):
        for now in (999,1200):
            with self.assertRaises(ValueError):a._validate(self.anchor,self.receipt,self.env,now)
        anchor=dict(self.anchor);anchor['signer_sha256']=None
        with self.assertRaises(ValueError):a._validate(anchor,self.receipt,self.env,1100)
        anchor=dict(self.anchor);anchor['target_host']='db.example.com'
        with self.assertRaises(ValueError):a._validate(anchor,self.receipt,self.env,1100)

    def test_duplicate_keys_rejected_by_parser(self):
        with self.assertRaises(ValueError):a._json(b'{"version":1,"version":1}')

    def test_anchor_directory_and_file_owner_and_write_permissions(self):
        from deployment_evidence import _read
        with tempfile.TemporaryDirectory(prefix='lajur-anchor-permissions-') as tmp:
            root=Path(tmp); data=root/'public.json'; data.write_bytes(b'{}'); data.chmod(0o644)
            self.assertEqual(_read(root,'public.json',os.getuid(),10),b'{}')
            with self.assertRaises(ValueError):_read(root,'public.json',os.getuid()+1,10)
            data.chmod(0o666)
            with self.assertRaises(ValueError):_read(root,'public.json',os.getuid(),10)
            data.chmod(0o644);root.chmod(0o777)
            try:
                with self.assertRaises(ValueError):_read(root,'public.json',os.getuid(),10)
            finally:root.chmod(0o700)

if __name__=='__main__':unittest.main()
