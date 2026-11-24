"""Offline private-listener policy tests; never opens a socket."""
import json
import unittest
from unittest.mock import patch
import dedicated_private_startup as p

class Tests(unittest.TestCase):
    def setUp(self):
        self.statement=dict(project='fixture-project',environment='fixture-environment',service='fixture-service',volume_name='fixture-volume',volume_id='fixture-volume-id',system_identifier='123',source_sha256='b'*64)
        self.anchor={'target_host':'fixture-db.railway.internal','ca_sha256':'a'*64}
        self.plan=dict(version=1,purpose='lajur-dedicated-private-v1',**self.statement,host=self.anchor['target_host'],ca_sha256=self.anchor['ca_sha256'],roles=['lajur_identity_web','lajur_a','lajur_b'],checks=dict(catalog=True,scram_roles=True,tls_material=True,private_interface=True),issued_at=1000,expires_at=1100)
    def check(self,plan=None,anchor=None,now=1050):return p._plan(json.dumps(plan or self.plan).encode(),self.statement,anchor or self.anchor,now)
    def test_expected_plan(self):self.assertEqual(self.check()['roles'],self.plan['roles'])
    def test_wrong_signer_scope_fails_closed(self):
        for field,value in [('system_identifier','999'),('volume_id','wrong'),('source_sha256','c'*64),('host','wrong.railway.internal'),('ca_sha256','b'*64),('roles',['lajur_identity_web','postgres','lajur_b']),('roles',['lajur_identity_web','lajur_a','lajur_a'])]:
            plan=dict(self.plan);plan[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):self.check(plan)
        checks=dict(self.plan['checks']);checks['tls_material']=False;plan=dict(self.plan,checks=checks)
        with self.assertRaises(ValueError):self.check(plan)
        with self.assertRaises(ValueError):self.check(now=1100)
    def test_hba_only_three_runtime_roles_tls_and_ula(self):
        text=p._hba(self.plan['roles'])
        self.assertEqual(text.count('hostssl lajur_pilot_qa '),3)
        self.assertIn('hostssl lajur_pilot_qa lajur_a fc00::/7 scram-sha-256',text)
        self.assertIn('hostnossl all all ::/0 reject',text)
        self.assertIn('host all all ::/0 reject',text)
        self.assertNotIn('hostssl lajur_pilot_qa lajur_qa_migrator ',text)
    def test_failed_preflight_never_starts_listener(self):
        with patch('dedicated_public_hold.await_public',side_effect=lambda values,**kwargs:values),patch('dedicated_anchor_materializer.materialize'),patch.object(p,'_check',side_effect=ValueError),patch.object(p.os,'execve') as execute,patch.object(p,'_write_hba') as write:
            with self.assertRaises(SystemExit):p.main()
            execute.assert_not_called();write.assert_not_called()
    def test_private_bind_is_exact_and_no_secret_env_is_inherited(self):
        with patch('dedicated_public_hold.await_public',side_effect=lambda values,**kwargs:values),patch('dedicated_anchor_materializer.materialize'),patch.object(p,'_check',return_value=(self.plan,'fd00::123')),patch.object(p,'_write_hba',return_value='/run/lajur-private/hba-fixture'),patch.object(p.os,'execve') as execute,patch.dict(p.os.environ,{'LAJUR_SECRET':'fixture-secret'}):
            p.main();path,args,env=execute.call_args.args
            self.assertEqual(path,'/usr/local/bin/gosu')
            self.assertIn('listen_addresses=fd00::123',args)
            self.assertIn('ssl=on',args)
            self.assertIn('hba_file=/run/lajur-private/hba-fixture',args)
            self.assertNotIn('LAJUR_SECRET',env)
if __name__=='__main__':unittest.main()
