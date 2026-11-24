"""Offline private preflight checks with no DNS, DB or network access."""
import hashlib,json,unittest
from types import SimpleNamespace
from unittest.mock import patch
import dedicated_private_preflight as pre

class Tests(unittest.TestCase):
    def setUp(self):
        self.statement=b'synthetic-signed-statement';self.source=b'synthetic-source'
        self.anchor=dict(target_host='fixture-db.railway.internal',ca_sha256='a'*64)
        self.registry=object();self.context=SimpleNamespace(target=SimpleNamespace(host=self.anchor['target_host'],ca_sha256=self.anchor['ca_sha256'],system_identifier='123',receipt=b'synthetic'),roles_for=lambda _:('lajur_identity_web','lajur_a','lajur_b'),recheck=lambda _:True)
    def prepare(self,credentials=None):
        def read(root,name,owner,limit):
            if name=='SOURCE-CANDIDATE.json':return self.source
            if name=='release.json':return json.dumps(self.anchor).encode()
            return b'a'*64
        def decode(values,name,limit):return self.statement if name=='LAJUR_PG_STARTUP_STATEMENT_B64' else b'fixture'
        def validate(statement,values,source,now):
            self.assertEqual(source,hashlib.sha256(self.source).hexdigest())
            return dict(project='fixture-project',environment='fixture-environment',service='fixture-service',volume_name='fixture-volume',volume_id='fixture-volume-id',system_identifier='123',source_sha256=source)
        with patch.object(pre,'check_credentials',side_effect=credentials),patch.object(pre.startup,'_decode',side_effect=decode),patch.object(pre,'_read',side_effect=read),patch.object(pre,'_verify_signature'),patch.object(pre.startup,'_statement',side_effect=validate),patch.object(pre.startup,'_anchor_matches'),patch.object(pre.private,'_tls') as tls,patch.object(pre.socket,'getaddrinfo',return_value=[(0,0,0,0,('fd00::1',5432))]),patch.object(pre.Path,'read_text',return_value='fixture'),patch.object(pre,'_binding',return_value='fd00::1'):
            return pre.prepare(object(),self.registry,self.context,{}),tls
    def test_plan_created_after_controls(self):
        plan,tls=self.prepare();self.assertEqual(plan['roles'],['lajur_identity_web','lajur_a','lajur_b']);self.assertTrue(all(plan['checks'].values()));tls.assert_called_once()
    def test_missing_role_credentials_fail_closed(self):
        with self.assertRaises(ValueError):self.prepare(ValueError('synthetic refusal'))
if __name__=='__main__':unittest.main()
