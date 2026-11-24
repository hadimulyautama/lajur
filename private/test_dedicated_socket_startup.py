"""Offline tests for socket-only startup; no DB or Railway is touched."""
import json
import unittest
from unittest.mock import patch
import dedicated_socket_startup as start

class Tests(unittest.TestCase):
    def setUp(self):
        self.item=dict(version=1,purpose='lajur-dedicated-socket-runtime-v1',project='fixture-project',environment='fixture-environment',service='fixture-service',deployment='fixture-deployment',volume_name='fixture-volume',volume_id='fixture-volume-id',mount='/var/lib/postgresql',pgdata='/var/lib/postgresql/18/docker',system_identifier='12345',source_sha256='a'*64,image_sha256='b'*64,issued_at=1000,expires_at=1100)
        self.env={'RAILWAY_PROJECT_ID':'fixture-project','RAILWAY_ENVIRONMENT_ID':'fixture-environment','RAILWAY_SERVICE_ID':'fixture-service','RAILWAY_DEPLOYMENT_ID':'fixture-deployment','RAILWAY_VOLUME_NAME':'fixture-volume','RAILWAY_VOLUME_MOUNT_PATH':'/var/lib/postgresql'}
    def check(self,item=None,env=None,now=1050):
        return start._statement(json.dumps(item or self.item).encode(),env or self.env,'a'*64,now)
    def test_expected_scope_accepted(self):self.assertEqual(self.check()['system_identifier'],'12345')
    def test_wrong_scope_rejected(self):
        for field,value in [('project','bad'),('environment','bad'),('service','bad'),('deployment','bad'),('volume_name','bad'),('mount','/other'),('pgdata','/other'),('source_sha256','b'*64),('image_sha256','bad'),('system_identifier','0')]:
            item=dict(self.item);item[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):self.check(item)
    def test_expired_and_overlong_statement_rejected(self):
        for now in (999,1100):
            with self.assertRaises(ValueError):self.check(now=now)
        item=dict(self.item);item['expires_at']=1000+30*86400+1
        with self.assertRaises(ValueError):self.check(item)
    def test_duplicate_or_extra_fields_rejected(self):
        with self.assertRaises(ValueError):start._statement(b'{"version":1,"version":1}',self.env,'a'*64,1050)
        item=dict(self.item);item['extra']='x'
        with self.assertRaises(ValueError):self.check(item)
    def test_external_anchor_requires_same_image_and_volume(self):
        anchor={name:'synthetic' for name in __import__('dedicated_release_attestation').ANCHOR_KEYS}
        anchor.update(version=1,**{key:self.item[key] for key in ('project','environment','service','volume_name','volume_id','image_sha256')})
        start._anchor_matches(self.item,anchor)
        for key in ('image_sha256','volume_id','service'):
            changed=dict(anchor);changed[key]='wrong'
            with self.subTest(key=key),self.assertRaises(ValueError):start._anchor_matches(self.item,changed)
    def test_unverified_start_never_executes_postgres(self):
        with patch('dedicated_public_hold.await_public',side_effect=lambda values,**kwargs:values),patch('dedicated_anchor_materializer.materialize'),patch.object(start,'_check',side_effect=ValueError),patch.object(start.os,'execve') as execute:
            with self.assertRaises(SystemExit):start.main()
            execute.assert_not_called()
    def test_verified_start_uses_socket_only_and_drops_inherited_env(self):
        with patch('dedicated_public_hold.await_public',side_effect=lambda values,**kwargs:values),patch('dedicated_anchor_materializer.materialize'),patch.object(start,'_check'),patch.object(start.os,'execve') as execute,patch.dict(start.os.environ,{'POSTGRES_PASSWORD':'synthetic-secret'}):
            start.main()
            path,args,env=execute.call_args.args
            self.assertEqual(path,'/usr/local/bin/gosu')
            self.assertEqual(args[:3],['gosu','postgres','/usr/lib/postgresql/18/bin/postgres'])
            self.assertIn('listen_addresses=',args)
            self.assertNotIn('POSTGRES_PASSWORD',env)
            self.assertNotIn('PGDATA',env)

if __name__=='__main__':unittest.main()
