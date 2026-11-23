"""Synthetic crypto fixture; does not create or read any database backup."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import baseline_envelope as e


class EnvelopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory(prefix='lajur-envelope-test-')
        cls.root=Path(cls.tmp.name).resolve()
        cls.openssl=Path(shutil.which('openssl')).resolve()
        for name in ('recipient','other'):
            subprocess.run([str(cls.openssl),'req','-x509','-newkey','rsa:2048','-nodes',
                '-keyout',str(cls.root/(name+'.key')),'-out',str(cls.root/(name+'.pem')),
                '-days','1','-subj','/CN=synthetic-fixture'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
        cls.cert=cls.root/'recipient.pem'
        cls.pins={'OPENSSL_PATH':str(cls.openssl),'OPENSSL_SHA256':hashlib.sha256(cls.openssl.read_bytes()).hexdigest(),
                  'RECIPIENT_CERT_SHA256':hashlib.sha256(cls.cert.read_bytes()).hexdigest(),
                  'EXECUTABLE_OWNER_UID':cls.openssl.stat().st_uid}

    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_real_fixture_encrypt_decrypt_and_wrong_recipient(self):
        plain=b'synthetic empty baseline archive bytes'
        with patch.multiple(e,**self.pins):encrypted,digest=e.encrypt_archive(plain,self.cert)
        self.assertNotIn(plain,encrypted)
        self.assertEqual(digest,hashlib.sha256(plain).hexdigest())
        def decrypt(name):
            return subprocess.run([str(self.openssl),'cms','-decrypt','-binary','-inform','DER',
                '-recip',str(self.root/(name+'.pem')),'-inkey',str(self.root/(name+'.key'))],
                input=encrypted,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=20)
        good=decrypt('recipient');self.assertEqual(good.returncode,0);self.assertEqual(good.stdout,plain)
        self.assertNotEqual(decrypt('other').returncode,0)

    def test_missing_wrong_pins_and_unbounded_input_denied(self):
        with self.assertRaises(ValueError):e.encrypt_archive(b'x',self.cert)
        with patch.multiple(e,**self.pins):
            for data in (b'',b'x'*(e.MAX_ARCHIVE_BYTES+1)):
                with self.subTest(size=len(data)),self.assertRaises(ValueError):e.encrypt_archive(data,self.cert)
            with patch.object(e,'RECIPIENT_CERT_SHA256','0'*64),self.assertRaises(ValueError):e.encrypt_archive(b'x',self.cert)
            link=self.root/'link.pem';link.symlink_to(self.cert)
            with self.assertRaises(ValueError):e.encrypt_archive(b'x',link)


if __name__=='__main__':unittest.main()
