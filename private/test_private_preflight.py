"""Offline validation of address matching and HBA generation; no sockets opened."""
import unittest
import hashlib
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace
from contextlib import nullcontext
from unittest.mock import patch
from private_preflight import _binding,_roles,_hba,postcheck,prepare,_tls_material

def registry():
    return SimpleNamespace(target=SimpleNamespace(host='fixture-beta.railway.internal',port=5432,database='lajur_pilot_qa',ca_sha256='a'*64),
        identity_role='lajur_identity_web',bindings=(SimpleNamespace(actor='a',company='A',role='lajur_tenant_a'),SimpleNamespace(actor='b',company='B',role='lajur_tenant_b')))

class Tests(unittest.TestCase):
    def setUp(self):
        self.host=patch('private_preflight.HOST','fixture-beta.railway.internal')
        self.host.start()
        self.addCleanup(self.host.stop)
        self.ca=patch('private_preflight.CA_SHA256','a'*64)
        self.ca.start()
        self.addCleanup(self.ca.stop)

    def test_runtime_target_pins_remain_closed(self):
        import manual_pilot_trusted_source as source
        self.assertIsNone(source._QA_HOST)
        self.assertIsNone(source._QA_CA_SHA256)
        with self.assertRaises(ValueError):source._assert_qa_registry(registry())

    def test_unpinned_host_remains_closed(self):
        with patch('private_preflight.HOST',None),self.assertRaises(ValueError):
            _roles(registry())
        with patch('private_preflight.CA_SHA256',None),self.assertRaises(ValueError):
            _roles(registry())
        r=registry();r.target.ca_sha256='b'*64
        with self.assertRaises(ValueError):_roles(r)
        r=registry();r.target.host='nonfixture.railway.internal'
        with patch('private_preflight.HOST',r.target.host),self.assertRaises(ValueError):_roles(r)

    def test_beta_socket_snapshot_rejects_old_target_and_tcp(self):
        import socket_target_preflight as guard
        valid=('postgres','postgres','postgres',True,'180007','/var/lib/postgresql/18/docker','')
        guard._validate_admin_snapshot(valid)
        for bad in (('postgres','postgres','postgres',True,'180007','/var/lib/postgresql/lajur-pg18-qa-v3',''),
                    ('postgres','postgres','postgres',False,'180007','/var/lib/postgresql/18/docker',''),
                    ('postgres','postgres','postgres',True,'180006','/var/lib/postgresql/18/docker','')):
            with self.subTest(snapshot=bad),self.assertRaises(ValueError):guard._validate_admin_snapshot(bad)
        self.assertFalse(guard.Evidence(True).target_attested)
        self.assertFalse(guard.Evidence(True).apply_allowed)

    def test_old_qa_environment_refused_before_path_reads(self):
        import socket_target_preflight as guard
        old={'RAILWAY_PROJECT_ID':'00000000-0000-4000-8000-000000000001','RAILWAY_ENVIRONMENT_ID':'00000000-0000-4000-8000-000000000005',
             'RAILWAY_SERVICE_ID':'00000000-0000-4000-8000-000000000006',
             'RAILWAY_VOLUME_NAME':'fixture-wrong-volume','RAILWAY_VOLUME_MOUNT_PATH':str(guard.ROOT)}
        with patch.dict(guard.os.environ,old,clear=True),patch.object(guard.os,'geteuid',return_value=0),patch.object(Path,'lstat') as read_path:
            with self.assertRaises(ValueError):guard.inspect_local_target()
            read_path.assert_not_called()

    def test_reader_registry_cannot_be_silently_partially_installed(self):
        r=registry()
        r.reader_bindings=(SimpleNamespace(actor=r.bindings[0].actor,company=r.bindings[0].company,role='lajur_reader_a'),)
        with self.assertRaisesRegex(ValueError, 'report reader installation unavailable'):
            _roles(r)
    def test_postgres_tls_material_requires_pinned_regular_ca(self):
        import private_preflight as module
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve();ca=root/'root.crt';ca.write_bytes(b'synthetic-public-ca');ca.chmod(0o600)
            pin=hashlib.sha256(ca.read_bytes()).hexdigest()
            with patch.object(module,'Path',return_value=root),patch.object(module.pwd,'getpwnam',return_value=SimpleNamespace(pw_uid=os.geteuid())),patch.object(module.subprocess,'run') as run:
                _tls_material(pin);run.assert_called_once()
                run.reset_mock()
                with self.assertRaises(ValueError):_tls_material('0'*64)
                run.assert_not_called()
                ca.unlink();ca.symlink_to('/dev/null')
                with self.assertRaises(ValueError):_tls_material(pin)
                run.assert_not_called()
    def test_private_address_must_match_unique_local_interface(self):
        line='fd000000000000000000000000000123 02 40 00 00 eth0'
        self.assertEqual(_binding(['fd00::123'],[line]),'fd00::123')
        for records,interfaces in [([], [line]),(['::1'],[line]),(['2001:db8::1'],[line]),(['fd00::124'],[line]),(['fd00::123','fd00::124'],[line]),(['fd00::123'],[line.replace('eth0','lo')]),(['fd00::123'],['bad'])]:
            with self.subTest(records=records),self.assertRaises(ValueError):_binding(records,interfaces)
    def test_roles_are_distinct_and_not_admin(self):
        r=registry();self.assertEqual(_roles(r),('lajur_identity_web','lajur_tenant_a','lajur_tenant_b'))
        for bad in ['postgres','lajur_qa_migrator','all','bad\nrole']:
            r=registry();r.bindings[0].role=bad
            with self.subTest(role=bad),self.assertRaises(ValueError):_roles(r)
        r=registry();r.bindings[1].company='A'
        with self.assertRaises(ValueError):_roles(r)
    def test_preflight_refuses_mutable_roles_and_returns_inert_plan(self):
        import psycopg
        from psycopg.pq import TransactionStatus
        import manual_pilot_trusted_source as trusted
        import pilot_registry_installation as proofs
        import phase_evidence as phases
        import socket_target_preflight as socket_check
        import private_preflight as module
        r=registry();r.target.ca_sha256='a'*64;r.target_id='synthetic-id';r.generation=1
        class Cursor:
            def __init__(self,rows):self.rows=rows
            def fetchone(self):return self.rows[0] if self.rows else None
            def fetchall(self):return self.rows
        class Connection:
            def __init__(self):self.info=SimpleNamespace(host='/var/run/postgresql',port=5432,transaction_status=TransactionStatus.IDLE);self.unsafe=False
            def transaction(self):return nullcontext()
            def execute(self,sql,args=None):
                if sql=='SET TRANSACTION READ ONLY':return Cursor([])
                self_test.assertTrue(sql.lstrip().upper().startswith('SELECT'))
                if 'FROM pg_catalog.pg_database d' in sql:return Cursor([('lajur_pilot_qa','postgres','postgres',True,'180007','/var/lib/postgresql/18/docker','','lajur_qa_migrator')])
                if 'FROM pg_catalog.pg_authid r' in sql:
                    return Cursor([(role,True,False,self.unsafe,False,False,False,False,False,True,True,False) for role in _roles(r)])
                if 'FROM lajur_private.principal_registry' in sql:
                    b=next(b for b in r.bindings if b.role==args[0]);return Cursor([(b.actor,b.company)])
                if 'FROM lajur_private.deployment_identity' in sql:return Cursor([('synthetic-id',1,'r',False,False,False,False,False,True,False,False,False)])
                raise AssertionError('unexpected SQL')
        self_test=self;admin=Connection();target=Connection()
        dns=[(None,None,None,None,('fd00::123',5432,0,0))]
        local_line='fd000000000000000000000000000123 02 40 00 00 eth0'
        with patch.object(trusted,'load_server_registry',return_value=r),patch.object(trusted,'_assert_qa_registry'), \
             patch.object(proofs,'verify_recovery_proofs',return_value=True),patch.object(phases,'verify_postinstall'), \
             patch.object(socket_check,'inspect_existing_socket',return_value=SimpleNamespace(socket_checks_passed=True,pilot_database_exists=True)), \
             patch.object(psycopg,'Connection',Connection),patch.object(module,'_tls_material'), \
             patch.object(module.socket,'getaddrinfo',return_value=dns),patch('pathlib.Path.read_text',return_value=local_line):
            plan=prepare(admin,target)
            self.assertEqual(plan.address,'fd00::123');self.assertFalse(plan.apply_allowed)
            self.assertIn('hostssl lajur_pilot_qa lajur_tenant_a',plan.hba)
            target.unsafe=True
            with self.assertRaises(ValueError):prepare(admin,target)
    def test_listener_postcheck_denies_without_postinstall_proof(self):
        import manual_pilot_trusted_source as trusted
        import pilot_registry_installation as proofs
        import standalone_target_registry as targets
        import phase_evidence as phases
        r=registry()
        with patch.object(trusted,'load_server_registry',return_value=r),patch.object(trusted,'_assert_qa_registry'), \
             patch.object(proofs,'verify_recovery_proofs',return_value=True),patch.object(phases,'verify_postinstall',side_effect=ValueError), \
             patch.object(targets,'server_role') as opener:
            with self.assertRaises(ValueError):postcheck(lambda:'synthetic-only')
            opener.assert_not_called()
    def test_postcheck_verifies_tls_and_both_bound_principals(self):
        import manual_pilot_trusted_source as trusted
        import pilot_registry_installation as proofs
        import phase_evidence as phases
        import standalone_target_registry as targets
        import verified_standalone as verified
        import draft_catalog_guard as catalog
        r=registry()
        for binding in r.bindings:binding.secret=lambda:'synthetic-only'
        class Connection:
            def __init__(self,role):self.role=role;self.pgconn=SimpleNamespace(ssl_in_use=True);self.closed=False
            def transaction(self):return nullcontext()
            def execute(self,sql):
                row=(self.role,self.role,'lajur_pilot_qa')
                if self.role!='lajur_identity_web':
                    binding=next(b for b in r.bindings if b.role==self.role);row+= (binding.company,binding.actor)
                return SimpleNamespace(fetchone=lambda:row)
            def close(self):self.closed=True
        connections={role:Connection(role) for role in _roles(r)}
        def opener(target,role,secret):return SimpleNamespace(open_connection=lambda:connections[role])
        with patch.object(trusted,'load_server_registry',return_value=r),patch.object(trusted,'_assert_qa_registry'),patch.object(proofs,'verify_recovery_proofs',return_value=True),patch.object(phases,'verify_postinstall'),patch.object(targets,'server_role',side_effect=opener), \
             patch.object(verified,'_ledger_marker') as marker,patch.object(catalog,'check_necessary_draft_catalog') as check:
            postcheck(lambda:'synthetic-only')
            self.assertEqual(marker.call_count,3);self.assertEqual(check.call_count,2)
        self.assertTrue(all(c.closed for c in connections.values()))
        connections={role:Connection(role) for role in _roles(r)}
        connections['lajur_tenant_a'].pgconn.ssl_in_use=False
        with patch.object(trusted,'load_server_registry',return_value=r),patch.object(trusted,'_assert_qa_registry'),patch.object(proofs,'verify_recovery_proofs',return_value=True),patch.object(phases,'verify_postinstall'),patch.object(targets,'server_role',side_effect=opener), \
             patch.object(verified,'_ledger_marker'),patch.object(catalog,'check_necessary_draft_catalog'):
            with self.assertRaises(ValueError):postcheck(lambda:'synthetic-only')
        self.assertTrue(connections['lajur_tenant_a'].closed)
    def test_hba_has_no_tcp_admin_or_plaintext(self):
        lines=_hba(_roles(registry())).splitlines()
        self.assertEqual(lines[:5],['local all postgres peer','local lajur_pilot_qa lajur_qa_migrator scram-sha-256','local all all reject','hostnossl all all 0.0.0.0/0 reject','hostnossl all all ::/0 reject'])
        self.assertEqual(lines[5:8],[f'hostssl lajur_pilot_qa {r} ::/0 scram-sha-256' for r in ('lajur_identity_web','lajur_tenant_a','lajur_tenant_b')])
        self.assertEqual(lines[8:],['host all all 0.0.0.0/0 reject','host all all ::/0 reject'])
if __name__=='__main__':unittest.main()
