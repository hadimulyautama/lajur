"""Synthetic signature and scope checks; no PG or Railway is used."""
import base64,hashlib,json,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import dedicated_anchor_materializer as m

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='lajur-anchor-test-');root=Path(cls.temp.name)
        def generate(name):
            key=root/(name+'.key');pub=root/(name+'.pub')
            subprocess.run(['/usr/bin/openssl','genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:2048','-out',str(key)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20)
            subprocess.run(['/usr/bin/openssl','pkey','-in',str(key),'-pubout','-out',str(pub)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=20)
            return key,pub.read_bytes()
        anchor_key,anchor_pub=generate('anchor');receipt_key,receipt_pub=generate('receipt')
        sha=lambda data:hashlib.sha256(data).hexdigest();b64=lambda data:base64.b64encode(data).decode()
        cls.signer_pin=sha(anchor_pub);cls.openssl_pin=sha(Path('/usr/bin/openssl').read_bytes())
        anchor=dict(version=1,project='fixture-project',environment='fixture-environment',service='fixture-service',volume_name='fixture-volume',volume_id='fixture-volume-id',image_sha256='a'*64,target_host='fixture-db.railway.internal',ca_sha256='b'*64,signer_sha256=sha(receipt_pub),config_key_sha256='c'*64,openssl_sha256=cls.openssl_pin)
        receipt=dict(version=1,purpose='lajur-disposable-pilot-target-v1',project=anchor['project'],environment=anchor['environment'],service=anchor['service'],deployment='fixture-deployment',volume_name=anchor['volume_name'],volume_id=anchor['volume_id'],mount='/var/lib/postgresql',image_sha256=anchor['image_sha256'],public_domains=0,tcp_proxies=0,system_identifier='12345',issued_at=1000,expires_at=1200)
        def signed(obj,key,name):
            payload=json.dumps(obj,sort_keys=True,separators=(',',':')).encode();data=root/(name+'.json');sig=root/(name+'.sig');data.write_bytes(payload)
            subprocess.run(['/usr/bin/openssl','dgst','-sha256','-sign',str(key),'-out',str(sig),str(data)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
            return payload,sig.read_bytes()
        anchor_raw,anchor_sig=signed(anchor,anchor_key,'anchor');receipt_raw,receipt_sig=signed(receipt,receipt_key,'receipt')
        cls.values=dict(RAILWAY_PROJECT_ID=anchor['project'],RAILWAY_ENVIRONMENT_ID=anchor['environment'],RAILWAY_SERVICE_ID=anchor['service'],RAILWAY_DEPLOYMENT_ID=receipt['deployment'],RAILWAY_VOLUME_NAME=anchor['volume_name'],RAILWAY_VOLUME_MOUNT_PATH=receipt['mount'],LAJUR_RELEASE_ANCHOR_B64=b64(anchor_raw),LAJUR_RELEASE_ANCHOR_SIGNATURE_B64=b64(anchor_sig),LAJUR_RELEASE_ANCHOR_SIGNER_B64=b64(anchor_pub),LAJUR_RELEASE_RECEIPT_B64=b64(receipt_raw),LAJUR_RELEASE_RECEIPT_SIGNATURE_B64=b64(receipt_sig),LAJUR_RELEASE_RECEIPT_SIGNER_B64=b64(receipt_pub))
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def verify(self,values=None,pin=None,now=1100):return m.verify_inputs(values or self.values,pin or self.signer_pin,self.openssl_pin,now)
    def test_both_signatures_and_scope_valid(self):self.assertEqual(set(self.verify()),{'release.json','receipt.json','receipt.sig','signer.pem'})
    def test_wrong_scope_expiry_or_signer_rejected(self):
        for key,value in [('RAILWAY_SERVICE_ID','wrong'),('RAILWAY_DEPLOYMENT_ID','wrong'),('RAILWAY_VOLUME_MOUNT_PATH','/wrong')]:
            altered=dict(self.values);altered[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):self.verify(altered)
        with self.assertRaises(ValueError):self.verify(pin='0'*64)
        with self.assertRaises(ValueError):self.verify(now=1200)
    def test_tampered_signature_and_private_key_rejected(self):
        altered=dict(self.values);sig=bytearray(base64.b64decode(altered['LAJUR_RELEASE_RECEIPT_SIGNATURE_B64']));sig[-1]^=1;altered['LAJUR_RELEASE_RECEIPT_SIGNATURE_B64']=base64.b64encode(sig).decode()
        with self.assertRaises(ValueError):self.verify(altered)
        altered=dict(self.values);altered['LAJUR_RELEASE_ANCHOR_SIGNER_B64']=base64.b64encode(b'-----BEGIN PRIVATE KEY-----\nx\n-----END PRIVATE KEY-----\n').decode()
        with self.assertRaises(ValueError):self.verify(altered)
    def test_nonroot_never_writes(self):
        with patch.object(m.os,'geteuid',return_value=99),patch.object(m.ROOT.__class__,'mkdir') as mkdir:
            with self.assertRaises(ValueError):m.materialize(self.values)
            mkdir.assert_not_called()
if __name__=='__main__':unittest.main()
