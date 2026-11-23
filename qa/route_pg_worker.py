"""Synthetic web worker: no fixture admin or migrator connection is provided."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from unittest.mock import patch
from contextlib import ExitStack, closing
from functools import wraps

PHASE='worker_setup'
ADMIN_DIAGNOSTIC='not_attempted'
HTTP_STATUS='NONE'
CHECKPOINT='none'
READER_SQLSTATE=None


def token(response):
    found = re.search(rb'name="csrfmiddlewaretoken" value="([^"]+)"', response.content)
    if not found:
        raise ValueError('fixture form unavailable')
    return found.group(1).decode('ascii')


def is_expected_password_denial(exc):
    """Accept only SQLSTATE or libpq's exact C-locale password failure."""
    state=getattr(exc,'sqlstate',None)
    if state == '28P01':
        return True
    if state is not None:
        return False
    return bool(re.search(r'(?:^|\s)FATAL:\s+password authentication failed for user "lajur_fixture_admin"(?:\r?\n|$)',str(exc)))


def expect_status(response, expected):
    """Preserve only a bounded HTTP status, never response content or data."""
    global HTTP_STATUS
    status=getattr(response,'status_code',None)
    HTTP_STATUS=str(status) if type(status) is int and 100 <= status <= 599 else 'NONE'
    if status != expected:
        raise AssertionError('fixture response unavailable')


def verify_admin_denied(connect, base, operational_error, port=55432):
    """A connection error is not proof that the admin credential was denied."""
    global ADMIN_DIAGNOSTIC
    try:
        probe=connect(host=str(base/('socket' if port==55432 else 'restore-socket')),port=port,dbname='lajur_draft_fixture',
                      user='lajur_fixture_admin',password='intentionally-wrong-fixture-password',connect_timeout=3)
    except operational_error as exc:
        if not is_expected_password_denial(exc):
            ADMIN_DIAGNOSTIC='unclassified_error'
            raise ValueError('fixture admin denial not established') from None
        ADMIN_DIAGNOSTIC='password_denied'
    else:
        probe.close()
        ADMIN_DIAGNOSTIC='unexpected_success'
        raise ValueError('fixture admin denial not established')


def observe(name, function):
    """Fixture-only trace of control flow, without values or altered decisions."""
    @wraps(function)
    def call(*args, **kwargs):
        global CHECKPOINT
        CHECKPOINT=name+'_entered'
        value=function(*args, **kwargs)
        CHECKPOINT=name+'_passed'
        if name == 'access' and value != (True, True):
            CHECKPOINT='access_denied'
        return value
    return call


class _ObservedReaderGuardConnection:
    # Preserve the actual connection's answers and exceptions. Never emit SQL,
    # catalogue values, identifiers, bind parameters, or exception messages.
    STAGES=(
        ('pg_get_functiondef(p.oid)', 'pins'),
        ('SELECT session_user,current_user', 'principal'),
        ('SELECT c.relname,c.relrowsecurity', 'tables'),
        ('SELECT c.relname,p.polcmd', 'policies'),
        ('SELECT count(*) FROM pg_catalog.pg_class c', 'writes'),
        ('SELECT count(*) FROM pg_catalog.pg_namespace n', 'schemas'),
        ('has_function_privilege(current_user,p.oid', 'execute_acl'),
    )

    def __init__(self, connection):
        self.connection=connection

    def __getattr__(self, name):
        return getattr(self.connection,name)

    def execute(self, query, *args, **kwargs):
        global CHECKPOINT, READER_SQLSTATE
        if type(query) is str:
            for marker, label in self.STAGES:
                if marker in query:
                    CHECKPOINT='reader_guard_'+label
                    break
        try:
            return self.connection.execute(query,*args,**kwargs)
        except Exception as exc:
            state=getattr(exc,'sqlstate',None)
            READER_SQLSTATE=state if type(state) is str and re.fullmatch(r'[0-9A-Z]{5}',state) else None
            raise


def observe_reader_guard(function):
    @wraps(function)
    def call(connection,*args,**kwargs):
        global CHECKPOINT, READER_SQLSTATE
        CHECKPOINT='reader_guard_entered'
        READER_SQLSTATE=None
        value=function(_ObservedReaderGuardConnection(connection),*args,**kwargs)
        CHECKPOINT='reader_guard_passed'
        return value
    return call


def main():
    global PHASE, ADMIN_DIAGNOSTIC, HTTP_STATUS
    value=json.load(sys.stdin)
    port=value.get('port')
    if type(port) is not int or port not in (55432,55433): raise ValueError('fixture port unavailable')
    if (port==55433) != (value.get('reopen') is not None): raise ValueError('fixture mode unavailable')
    base=Path(value['base']).resolve(strict=True)
    if base.parent!=Path('/tmp').resolve() or not base.name.startswith('hosted-login-fixture-'):
        raise ValueError('fixture scope unavailable')
    if any(key.startswith('PG') or key in ('DATABASE_URL','LAJUR_QA_MIGRATOR') for key in os.environ):
        raise ValueError('external connection unavailable')
    fixture_root=base/('signed-registry' if port==55432 else 'signed-registry-restore')
    config=fixture_root/'config'; secrets=fixture_root/'secrets'
    public=(config/'signer.pem').read_bytes()
    import django
    PHASE='django_setup'
    django.setup()
    from django.conf import settings
    settings.DATABASES['default']['OPTIONS']['hostaddr']='127.0.0.1'
    settings.DATABASES['default']['PORT']=str(port)
    if port==55433:
        from qa.wsgi_fixture_client import Client
    else:
        from django.test import Client
    from operator_registry import load_signed_registry
    PHASE='signed_registry'
    registry=load_signed_registry(config_root=config,secrets_root=secrets,owner_uid=os.getuid(),service_group=os.getgid(),
        config_key_sha256=hashlib.sha256(public).hexdigest(),
        openssl_sha256=hashlib.sha256(Path('/usr/bin/openssl').read_bytes()).hexdigest())
    import psycopg
    real_connect=psycopg.connect
    # Distinguish a live, correctly scoped fixture from a generic connection
    # failure before checking the rejected administrator credential.
    PHASE='identity_probe'
    from django.db import connection
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(),session_user,current_user,(SELECT ssl FROM pg_catalog.pg_stat_ssl WHERE pid=pg_catalog.pg_backend_pid()),current_setting('server_version_num')")
        if cursor.fetchone()!=('lajur_draft_fixture','fixture_identity_web','fixture_identity_web',True,'180007'):
            raise ValueError('fixture identity unavailable')
    PHASE='admin_denial'
    verify_admin_denied(real_connect, base, psycopg.OperationalError, port)
    def connect_loopback(**values):
        global CHECKPOINT
        CHECKPOINT='role_connect_entered'
        if (values.get('host')!='identity.railway.internal' or values.get('port')!=port
            or values.get('dbname')!='lajur_draft_fixture' or values.get('sslmode')!='verify-full'):
            raise ValueError('fixture connection unavailable')
        connection=real_connect(hostaddr='127.0.0.1',**values)
        CHECKPOINT='role_connect_passed'
        return connection
    def login(client,email):
        global HTTP_STATUS
        HTTP_STATUS='NONE'
        response=client.get('/login',secure=True)
        expect_status(response,200)
        HTTP_STATUS='NONE'
        response=client.post('/login',{'email':email,'password':value['login_password'],'csrfmiddlewaretoken':token(response)},secure=True)
        expect_status(response,302)
        assert response['Location']=='/companies'
    # This fixture uses a real signature and PG role/ACL/fence, but deliberately
    # substitutes release-only receipt admission and maps TLS to loopback.
    from hosted_profile import draft_store, identity_target, trial_balance_reader, registry as registry_module
    import verified_standalone
    with ExitStack() as stack:
        # Fixture-only substitution: never accepted by hosted release code.
        stack.enter_context(patch('hosted_profile.report_trust_anchor.EXPECTED_FUNCTIONS',value['fixture_function_pins']))
        stack.enter_context(patch.object(registry_module,'current_registry',observe('registry',lambda: registry)))
        stack.enter_context(patch('standalone_target_registry.connect',side_effect=connect_loopback))
        stack.enter_context(patch.object(identity_target,'verify_identity_registry',observe('identity',identity_target.verify_identity_registry)))
        stack.enter_context(patch.object(verified_standalone,'_validate',observe('registry_validate',verified_standalone._validate)))
        stack.enter_context(patch.object(trial_balance_reader,'_reader_guard',observe_reader_guard(trial_balance_reader._reader_guard)))
        stack.enter_context(patch.object(trial_balance_reader,'_trial_balance_for_verified_reader',observe('report_query',trial_balance_reader._trial_balance_for_verified_reader)))
        for name,label in (('active_membership','membership'),('draft_access','access'),('_fence','fence'),
                           ('check_necessary_draft_catalog','catalog'),('_check_account_scope','accounts')):
            stack.enter_context(patch.object(draft_store,name,observe(label,getattr(draft_store,name))))
        # Independently check both synthetic readers before testing the HTTP
        # route. This uses the unchanged guard (observed only for diagnostics),
        # signed fixture bindings, and the same verified TLS connector.
        from standalone_target_registry import server_role
        readers=registry.reader_bindings
        if len(readers)!=2:
            raise ValueError('fixture reader preflight unavailable')
        for suffix,phase in (('a','reader_preflight_a'),('b','reader_preflight_b')):
            PHASE=phase; HTTP_STATUS='NONE'
            role='lajur_fixture_read_'+suffix
            company=value['company_'+suffix]
            matches=[b for b in readers if b.role==role and b.company==company]
            if len(matches)!=1:
                raise ValueError('fixture reader preflight unavailable')
            binding=matches[0]
            with closing(server_role(registry.target,binding.role,binding.secret).open_connection()) as reader:
                with reader.transaction():
                    reader.execute('SET TRANSACTION READ ONLY')
                    if reader.execute('SHOW transaction_read_only').fetchone()!=('on',):
                        raise ValueError('fixture reader preflight unavailable')
                    trial_balance_reader._reader_guard(reader,binding.actor,binding.company,binding.role)
        PHASE='login_a'; HTTP_STATUS='NONE'
        client=Client(enforce_csrf_checks=True,HTTP_HOST='lajur.example.test',HTTP_ORIGIN='https://lajur.example.test')
        login(client,'a@fixture.invalid')
        PHASE='company_a'; HTTP_STATUS='NONE'
        page=client.get('/companies',secure=True)
        expect_status(page,200)
        HTTP_STATUS='NONE'
        expect_status(client.post('/companies/switch',{'company_id':value['company_a'],'csrfmiddlewaretoken':token(page)},secure=True),302)
        PHASE='report_a_before'; HTTP_STATUS='NONE'
        first_report=client.get('/reports/trial?start=2026-01-01&end=2026-01-31',secure=True)
        expect_status(first_report,200)
        assert b'125000' in first_report.content and b'250000' not in first_report.content
        if value.get('reopen') is not None:
            from uuid import UUID
            ids=value['reopen']
            if type(ids) is not dict or set(ids)!={'draft_id','draft_b_id'} or any(str(UUID(ids[k]))!=ids[k] for k in ids):
                raise ValueError('fixture reopen unavailable')
            PHASE='draft_reopen_a'; HTTP_STATUS='NONE'
            detail=client.get('/manual-drafts/'+ids['draft_id'],secure=True)
            expect_status(detail,200);assert b'Draf lewat UI' in detail.content
            PHASE='login_company_b'; HTTP_STATUS='NONE'
            other=Client(enforce_csrf_checks=True,HTTP_HOST='lajur.example.test',HTTP_ORIGIN='https://lajur.example.test')
            login(other,'b@fixture.invalid')
            page=other.get('/companies',secure=True)
            expect_status(other.post('/companies/switch',{'company_id':value['company_b'],'csrfmiddlewaretoken':token(page)},secure=True),302)
            PHASE='report_b'; HTTP_STATUS='NONE'
            other_report=other.get('/reports/trial?start=2026-01-01&end=2026-01-31',secure=True)
            expect_status(other_report,200);assert b'250000' in other_report.content and b'125000' not in other_report.content
            expect_status(other.get('/manual-drafts/'+ids['draft_id'],secure=True),403)
            expect_status(other.get('/manual-drafts/'+ids['draft_b_id'],secure=True),200)
            print(json.dumps(ids));return
        PHASE='draft_form_a'; HTTP_STATUS='NONE'
        form=client.get('/manual-drafts',secure=True)
        expect_status(form,200)
        PHASE='draft_save_a'; HTTP_STATUS='NONE'
        result=client.post('/manual-drafts',{'date':'2026-01-01','description':'Draf lewat UI',
            'debit_account':'a-expense','credit_account':'a-cash','amount':'125000',
            'csrfmiddlewaretoken':token(form)},secure=True)
        expect_status(result,302)
        assert re.fullmatch(r'/manual-drafts/[0-9a-f-]{36}',result['Location'])
        path=result['Location']
        PHASE='logout_relogin_a'; HTTP_STATUS='NONE'
        page=client.get('/companies',secure=True)
        expect_status(client.post('/logout',{'csrfmiddlewaretoken':token(page)},secure=True),302)
        login(client,'a@fixture.invalid')
        page=client.get('/companies',secure=True)
        expect_status(client.post('/companies/switch',{'company_id':value['company_a'],'csrfmiddlewaretoken':token(page)},secure=True),302)
        PHASE='draft_reopen_a'; HTTP_STATUS='NONE'
        detail=client.get(path,secure=True)
        expect_status(detail,200)
        assert b'Draf lewat UI' in detail.content
        PHASE='report_a_after'; HTTP_STATUS='NONE'
        second_report=client.get('/reports/trial?start=2026-01-01&end=2026-01-31',secure=True)
        expect_status(second_report,200)
        assert second_report.content==first_report.content
        PHASE='reader_missing'; HTTP_STATUS='NONE'
        from dataclasses import replace
        without_reader=replace(registry,reader_bindings=tuple(b for b in registry.reader_bindings if b.company!=value['company_a']))
        with patch('hosted_profile.registry.current_registry',return_value=without_reader):
            expect_status(client.get('/reports/trial?start=2026-01-01&end=2026-01-31',secure=True),403)
        PHASE='login_company_b'; HTTP_STATUS='NONE'
        other=Client(enforce_csrf_checks=True,HTTP_HOST='lajur.example.test',HTTP_ORIGIN='https://lajur.example.test')
        login(other,'b@fixture.invalid')
        page=other.get('/companies',secure=True)
        expect_status(other.post('/companies/switch',{'company_id':value['company_b'],'csrfmiddlewaretoken':token(page)},secure=True),302)
        PHASE='report_b'; HTTP_STATUS='NONE'
        other_report=other.get('/reports/trial?start=2026-01-01&end=2026-01-31',secure=True)
        expect_status(other_report,200)
        assert b'250000' in other_report.content and b'125000' not in other_report.content
        PHASE='viewer_denied'; HTTP_STATUS='NONE'
        viewer=Client(enforce_csrf_checks=True,HTTP_HOST='lajur.example.test',HTTP_ORIGIN='https://lajur.example.test')
        login(viewer,'viewer@fixture.invalid')
        viewer_page=viewer.get('/companies',secure=True)
        expect_status(viewer.post('/companies/switch',{'company_id':value['company_a'],'csrfmiddlewaretoken':token(viewer_page)},secure=True),302)
        expect_status(viewer.get('/reports/trial?start=2026-01-01&end=2026-01-31',secure=True),403)
        expect_status(viewer.get('/manual-drafts',secure=True),403)
        PHASE='draft_isolation_b'; HTTP_STATUS='NONE'
        listing=other.get('/manual-drafts',secure=True)
        expect_status(listing,200)
        assert b'Draf lewat UI' not in listing.content
        expect_status(other.get(path,secure=True),403)
        PHASE='draft_save_b'; HTTP_STATUS='NONE'
        created_b=other.post('/manual-drafts',{'date':'2026-01-02','description':'Draf B unik',
            'debit_account':'b-expense','credit_account':'b-cash','amount':'250000',
            'csrfmiddlewaretoken':token(listing)},secure=True)
        expect_status(created_b,302)
        assert re.fullmatch(r'/manual-drafts/[0-9a-f-]{36}',created_b['Location'])
        assert b'Draf B unik' in other.get('/manual-drafts',secure=True).content
        assert b'Draf B unik' not in client.get('/manual-drafts',secure=True).content
    print(json.dumps({'draft_id':path.rsplit('/',1)[1],'draft_b_id':created_b['Location'].rsplit('/',1)[1]}))


if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        category=type(exc).__name__
        if category not in {'AssertionError','ValueError','PermissionDenied','OperationalError','ProgrammingError','IntegrityError'}:
            category='OTHER'
        state=getattr(exc,'sqlstate',None)
        if state is None and CHECKPOINT.startswith('reader_guard_'):
            state=READER_SQLSTATE
        if not isinstance(state,str) or not re.fullmatch(r'[0-9A-Z]{5}',state):
            state='NONE'
        admin=ADMIN_DIAGNOSTIC if PHASE=='admin_denial' else 'not_applicable'
        raise SystemExit('WORKER_FAILURE stage='+PHASE+' category='+category+' sqlstate='+state+' admin='+admin+' http='+HTTP_STATUS+' checkpoint='+CHECKPOINT) from None
