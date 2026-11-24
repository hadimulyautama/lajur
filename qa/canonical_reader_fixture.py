"""Disposable canonical-PG reader integration; never imported by hosted web.

Temporary source-signed fixture registry and function pins are test-only. The
socket test substitutes ingress/TLS transport; it proves neither Railway nor
operational release authority. It uses real PG roles, RLS, Django membership,
reader fence and canonical ledger query in a fresh isolated cluster.
"""
import base64
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import psycopg
from psycopg import sql
from django.core.exceptions import PermissionDenied


def exercise_canonical_reader(root,sock,config,users,companies,viewer,company_ids):
    if Path(root).resolve().parent!=Path('/tmp').resolve() or not Path(root).name.startswith('lajur-canonical-fixture-'):
        raise ValueError('fixture target unavailable')
    pairs=[(users[0],companies[0],'a'),(users[1],companies[1],'b'),(users[0],companies[1],'ab')]
    with psycopg.connect(host=str(sock),port=55434,dbname=config['dbname'],user='lajur_bootstrap',autocommit=True) as admin:
        if admin.execute("SELECT session_user,current_database(),inet_server_addr() IS NULL,current_setting('listen_addresses'),current_setting('server_version_num')").fetchone()!=('lajur_bootstrap','lajur_canonical_fixture',True,'','180007'):
            raise ValueError('fixture target unavailable')
        for role in ('lajur_report_resolver','lajur_draft_auditor','lajur_draft_fence_owner'):
            admin.execute(sql.SQL('CREATE ROLE {} NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS').format(sql.Identifier(role)))
        for role in ('fixture_identity_web','fixture_draft_a','fixture_draft_b','fixture_draft_ab','fixture_reader_a','fixture_reader_b','fixture_reader_ab'):
            admin.execute(sql.SQL('CREATE ROLE {} LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS').format(sql.Identifier(role)))
        admin.execute('GRANT CONNECT ON DATABASE lajur_canonical_fixture TO fixture_identity_web,fixture_draft_a,fixture_draft_b,fixture_draft_ab,fixture_reader_a,fixture_reader_b,fixture_reader_ab')
        admin.execute('CREATE TABLE lajur_private.principal_registry(principal name PRIMARY KEY,principal_oid oid NOT NULL UNIQUE,actor_id uuid NOT NULL,company_id uuid NOT NULL)')
        for user,company,suffix in pairs:
            for purpose in ('draft','reader'):
                role='fixture_'+purpose+'_'+suffix
                admin.execute('INSERT INTO lajur_private.principal_registry SELECT rolname,oid,%s,%s FROM pg_catalog.pg_roles WHERE rolname=%s',(user.id,company.id,role))
        for function,column in (('current_actor','actor_id'),('current_company','company_id')):
            # Both identifiers are fixed by this fixture, not request input.
            admin.execute(sql.SQL("CREATE FUNCTION lajur_private.{}() RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$ SELECT b.{} FROM lajur_private.principal_registry b JOIN pg_catalog.pg_roles r ON r.oid=b.principal_oid AND r.rolname=b.principal WHERE b.principal=session_user $$").format(sql.Identifier(function),sql.Identifier(column)))
        admin.execute('REVOKE ALL ON ALL FUNCTIONS IN SCHEMA lajur_private FROM PUBLIC')
        admin.execute('GRANT USAGE,CREATE ON SCHEMA lajur_private TO lajur_report_resolver')
        admin.execute('GRANT SELECT ON lajur_private.principal_registry TO lajur_report_resolver')
        for function in ('current_actor','current_company'):
            admin.execute(sql.SQL('ALTER FUNCTION lajur_private.{}() OWNER TO lajur_report_resolver').format(sql.Identifier(function)))
        admin.execute('REVOKE CREATE ON SCHEMA lajur_private FROM lajur_report_resolver')
        for name in ('draft_tenant_rls_candidate.sql','0014_draft_audit_candidate.sql','0015_draft_fence_candidate.sql'):
            admin.execute((Path('/app/qa')/name).read_text())
        # Only these native identity trigger functions have the default PUBLIC
        # EXECUTE ACL. The reader guard intentionally refuses that exposure.
        native_triggers=('native_audit_immutable','native_profile_immutable',
                         'job_guard_durablejob','job_guard_jobattempt',
                         'job_guard_outboxevent','job_guard_localinbox',
                         'native_api_grant_guard')
        for name in native_triggers:
            admin.execute(sql.SQL('REVOKE EXECUTE ON FUNCTION {}() FROM PUBLIC').format(sql.Identifier('lajur_identity',name)))
        # Canonical installer leaves functions executable by PUBLIC. Fixture-only
        # revocation demonstrates the minimum reader policy without changing it.
        admin.execute('REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA ledger FROM PUBLIC')
        admin.execute('GRANT USAGE ON SCHEMA lajur_identity TO fixture_identity_web')
        for table in ('django_runtime_user','django_runtime_company','django_runtime_companyrole','django_runtime_membership','django_runtime_hostedadminadmission'):
            admin.execute(sql.SQL('GRANT SELECT ON {} TO fixture_identity_web').format(sql.Identifier('lajur_identity',table)))
        from hosted_profile.reader_policy_ddl import candidate_reader_policy
        for _user,_company,suffix in pairs:
            for statement in candidate_reader_policy('fixture_reader_'+suffix):admin.execute(statement)
        from qa.fixture_reader_checks import check_readers
        with psycopg.connect(host=str(sock),port=55434,dbname=config['dbname'],user='fixture_reader_a',autocommit=True) as a, psycopg.connect(host=str(sock),port=55434,dbname=config['dbname'],user='fixture_reader_b',autocommit=True) as b:
            check_readers(a,b,company_ids[0],company_ids[1])
            for reader in (a,b):
                for name in native_triggers:
                    if reader.execute('SELECT pg_catalog.has_function_privilege(current_user,pg_catalog.to_regprocedure(%s),\'EXECUTE\')',('lajur_identity.'+name+'()',)).fetchone()!=(False,):
                        raise AssertionError('native trigger ACL unavailable')
        print('PASS canonical reader RLS and direct-write denial on synthetic target',flush=True)
        rows=admin.execute("""SELECT n.nspname,p.proname,pg_catalog.pg_get_functiondef(p.oid),r.rolname,p.prosecdef
            FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace JOIN pg_catalog.pg_roles r ON r.oid=p.proowner
            WHERE p.pronargs=0 AND ((n.nspname='lajur_private' AND p.proname IN ('current_actor','current_company')) OR
            (n.nspname='lajur_identity' AND p.proname='lock_draft_authority'))""").fetchall()
        owners={'lajur_private.current_actor':('lajur_report_resolver',True),'lajur_private.current_company':('lajur_report_resolver',True),'lajur_identity.lock_draft_authority':('lajur_draft_fence_owner',True)}
        pins={}
        for schema,name,definition,owner,definer in rows:
            key=schema+'.'+name
            if key in pins or (owner,definer)!=owners.get(key):raise ValueError('fixture pin unavailable')
            pins[key]={'sha256':hashlib.sha256(definition.encode()).hexdigest(),'owner':owner,'security_definer':definer}
        if set(pins)!=set(owners):raise ValueError('fixture pin unavailable')
    # Generate a v2 signed registry from disposable public inputs and secrets.
    directory=Path(root)/'signed-canonical';directory.mkdir(mode=0o700)
    config_dir=directory/'config';secrets_dir=directory/'secrets';config_dir.mkdir(mode=0o700);secrets_dir.mkdir(mode=0o700)
    ca=b'synthetic-ca-for-socket-only-test';(config_dir/'ca.pem').write_bytes(ca);(config_dir/'ca.pem').chmod(0o600)
    bindings=[];secret_for_role={}
    for user,company,suffix in pairs:
        for purpose in ('draft','reader'):
            role='fixture_'+purpose+'_'+suffix;secret='fixture-secret-'+role;index=len(bindings)
            bindings.append({'actor':str(user.id),'company':str(company.id),'role':role,'capability':'draft_write' if purpose=='draft' else 'report_read'})
            (secrets_dir/('ledger-'+str(index)+'.secret')).write_text(secret);(secrets_dir/('ledger-'+str(index)+'.secret')).chmod(0o600)
            secret_for_role[role]=secret
    now=int(time.time());payload={'version':2,'purpose':'lajur-manual-pilot-registry','target_id':str(uuid4()),'generation':1,
        'host':'identity.railway.internal','port':55434,'database':config['dbname'],'ca_sha256':hashlib.sha256(ca).hexdigest(),
        'identity_role':'fixture_identity_web','public_host':'lajur.example.test','ingress_profile':'canonical-browser-v1',
        'bindings':bindings,'issued_at':now-1,'expires_at':now+600}
    raw=json.dumps(payload,sort_keys=True,separators=(',',':')).encode()
    signer=subprocess.run([sys.executable,'-I','-B','/app/qa/fixture_sign.py'],input=raw,capture_output=True,check=True,timeout=30,env={'PATH':'/usr/bin:/bin','HOME':str(root),'LANG':'C'})
    signed=json.loads(signer.stdout)
    for name,data in (('config.json',raw),('signer.pem',base64.b64decode(signed['public_b64'],validate=True)),('config.sig',base64.b64decode(signed['signature_b64'],validate=True))):
        (config_dir/name).write_bytes(data);(config_dir/name).chmod(0o600)
    from operator_registry import load_signed_registry
    registry=load_signed_registry(config_root=config_dir,secrets_root=secrets_dir,owner_uid=os.getuid(),service_group=os.getgid(),config_key_sha256=hashlib.sha256((config_dir/'signer.pem').read_bytes()).hexdigest(),openssl_sha256=hashlib.sha256(Path('/usr/bin/openssl').read_bytes()).hexdigest())
    # Identity queries use only this limited role, never bootstrap.
    from django.conf import settings
    from django.db import connections
    connections.close_all();settings.DATABASES['default']['USER']='fixture_identity_web'
    def opener(target,role,secret):
        if role not in secret_for_role or secret()!=secret_for_role[role] or not role.startswith('fixture_reader_'):
            raise ValueError('fixture role unavailable')
        return SimpleNamespace(open_connection=lambda:psycopg.connect(host=str(sock),port=55434,dbname=config['dbname'],user=role,autocommit=True))
    from hosted_profile.report_views import trial
    from django.test import RequestFactory
    factory=RequestFactory()
    with ExitStack() as stack:
        stack.enter_context(patch('hosted_profile.registry.current_registry',return_value=registry))
        stack.enter_context(patch('hosted_profile.identity_target.verify_identity_registry'))  # Socket-only fixture; TLS not claimed.
        stack.enter_context(patch('standalone_target_registry.server_role',side_effect=opener))
        stack.enter_context(patch('hosted_profile.report_trust_anchor.EXPECTED_FUNCTIONS',pins))
        for user,company,expected,other in ((users[0],companies[0],b'12500000',b'25000000'),(users[1],companies[1],b'25000000',b'12500000'),(users[0],companies[1],b'25000000',b'12500000')):
            request=factory.get('/reports/trial',{'start':'2026-01-01','end':'2026-01-31'});request.user=user;request.session={'active_company':str(company.id)}
            response=trial(request)
            if response.status_code!=200 or expected not in response.content or other in response.content:raise AssertionError('canonical report unavailable')
        from dataclasses import replace
        without_reader=replace(registry,reader_bindings=tuple(b for b in registry.reader_bindings if (b.actor,b.company)!=(str(users[0].id),company_ids[0])))
        request=factory.get('/reports/trial',{'start':'2026-01-01','end':'2026-01-31'});request.user=users[0];request.session={'active_company':company_ids[0]}
        with patch('hosted_profile.registry.current_registry',return_value=without_reader):
            try:trial(request)
            except PermissionDenied:pass
            else:raise AssertionError('unbound report unexpectedly allowed')
        request=factory.get('/reports/trial',{'start':'2026-01-01','end':'2026-01-31'});request.user=viewer;request.session={'active_company':company_ids[0]}
        try:trial(request)
        except PermissionDenied:pass
        else:raise AssertionError('viewer report unexpectedly allowed')
    connections.close_all()
    print('PASS signed capability, real tenant fence and session-bound canonical reports; fixture transport only',flush=True)
