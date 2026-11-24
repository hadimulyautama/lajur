"""Offline synthetic receipt tests; these do not attest any Railway target."""
import hashlib,json,unittest
from types import SimpleNamespace
from unittest.mock import patch
import psycopg
from psycopg.pq import TransactionStatus
import disposable_binding as b
import disposable_target as t

PINS=dict(PROJECT='fixture-project',ENVIRONMENT='fixture-env',SERVICE='fixture-service',VOLUME='fixture-volume')
ENV=dict(RAILWAY_PROJECT_ID=PINS['PROJECT'],RAILWAY_ENVIRONMENT_ID=PINS['ENVIRONMENT'],RAILWAY_SERVICE_ID=PINS['SERVICE'],RAILWAY_VOLUME_NAME=PINS['VOLUME'])
DOC=dict(version=1,purpose='lajur-disposable-pilot-target-v1',project=PINS['PROJECT'],environment=PINS['ENVIRONMENT'],service=PINS['SERVICE'],deployment='fixture-deployment',volume_id='fixture-volume-id',volume_name=PINS['VOLUME'],mount='/var/lib/postgresql',image_sha256='a'*64,public_domains=0,tcp_proxies=0,system_identifier='123456789',issued_at=1000,expires_at=1200)
def data(doc):return json.dumps(doc,sort_keys=True,separators=(',',':')).encode()
def pins(raw):return dict(TRUSTED_RECEIPT_SHA256=hashlib.sha256(raw).hexdigest(),DEPLOYMENT_ID=DOC['deployment'],VOLUME_ID=DOC['volume_id'],IMAGE_SHA256=DOC['image_sha256'],SYSTEM_IDENTIFIER=DOC['system_identifier'])
class FakeConnection:
    def __init__(self,row=None):self.info=SimpleNamespace(host=t.SOCKET,port=5432,transaction_status=TransactionStatus.INTRANS);self.row=row or ('postgres','postgres','postgres',True,'180007','',t.PGDATA,DOC['system_identifier'],0,0,0,0,0);self.count=0
    def execute(self,query):self.count+=1;return SimpleNamespace(fetchone=lambda:self.row)
class Tests(unittest.TestCase):
    def test_default_pins_deny(self):
        with self.assertRaises(ValueError):b._check_receipt(data(DOC),1100)
    def test_exact_fixture_and_each_wrong_metadata_value(self):
        raw=data(DOC)
        with patch.multiple(t,**PINS),patch.multiple(b,**pins(raw)):
            self.assertEqual(b._check_receipt(raw,1100)['service'],PINS['SERVICE'])
            with self.assertRaises(ValueError):b._check_receipt(raw+b' ',1100)
            with self.assertRaises(ValueError):b._check_receipt(raw,1200)
            for key,value in [('project','wrong'),('environment','wrong'),('service','wrong'),('deployment','wrong'),('volume_id','wrong'),('mount','/wrong'),('image_sha256','b'*64),('public_domains',1),('tcp_proxies',1),('system_identifier','42')]:
                altered=data({**DOC,key:value})
                with self.subTest(key=key),patch.object(b,'TRUSTED_RECEIPT_SHA256',hashlib.sha256(altered).hexdigest()),self.assertRaises(ValueError):b._check_receipt(altered,1100)
    def test_real_session_contract_and_no_authorization(self):
        raw=data(DOC);conn=FakeConnection()
        with patch.multiple(t,**PINS),patch.multiple(b,**pins(raw)),patch.dict(os_environ(),ENV,clear=True),patch.object(b.time,'time',return_value=1100),patch.object(psycopg,'Connection',FakeConnection):
            result=b.verify_on_same_session(conn,raw)
            self.assertTrue(result.metadata_matches and result.cluster_matches)
            self.assertFalse(result.install_authorized);self.assertEqual(conn.count,1)
            conn.info.transaction_status=TransactionStatus.IDLE
            with self.assertRaises(ValueError):b.verify_on_same_session(conn,raw)
            conn.info.transaction_status=TransactionStatus.INTRANS;conn.row=(*conn.row[:7],'99',*conn.row[8:])
            with self.assertRaises(ValueError):b.verify_on_same_session(conn,raw)
            conn.row=('postgres','web','web',True,'180007','',t.PGDATA,DOC['system_identifier'],0,0,0,0,0)
            with self.assertRaises(ValueError):b.verify_on_same_session(conn,raw)
            conn.row=('postgres','postgres','postgres',True,'180007','',t.PGDATA,DOC['system_identifier'],1,0,0,0,0)
            with self.assertRaises(ValueError):b.verify_on_same_session(conn,raw)
            conn.info.host='other-socket'
            with self.assertRaises(ValueError):b.verify_on_same_session(conn,raw)
def os_environ():
    import os
    return os.environ
if __name__=='__main__':unittest.main()
