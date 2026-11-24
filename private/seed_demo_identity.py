"""Candidate one-shot QA identity seed; never imported by web startup.

No connection or data is created at import. Requires an already provisioned,
signed QA registry and principal bindings, separately installed migrations and
audit trigger. Credentials must arrive through an authorized private operator
channel, never in this file or logs. No account/ledger seeding is performed.
"""
from uuid import UUID
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import connection, transaction

_MIGRATOR = 'lajur_qa_migrator'


def _guard(registry):
    if connection.vendor != 'postgresql' or not connection.in_atomic_block:
        raise ValueError('QA seed target unavailable')
    with connection.cursor() as cur:
        cur.execute("""SELECT current_database(),session_user,current_user,inet_server_addr() IS NULL,
          current_setting('server_version_num'),current_schema(),
          r.rolsuper,r.rolbypassrls,r.rolcreatedb,r.rolcreaterole,r.rolreplication
          FROM pg_catalog.pg_roles r WHERE r.rolname=session_user""")
        if tuple(cur.fetchone() or ()) != (registry.target.database,_MIGRATOR,_MIGRATOR,True,
                                            '180007','lajur_identity',False,False,False,False,False):
            raise ValueError('QA seed target unavailable')
        cur.execute('SELECT target_id::text,generation FROM lajur_private.deployment_identity WHERE singleton IS TRUE')
        if cur.fetchall()!=[(registry.target_id,registry.generation)]:
            raise ValueError('QA seed target unavailable')
        cur.execute("SELECT count(*) FROM lajur_identity.django_migrations WHERE app='django_runtime' AND name IN ('0012_manual_journal_draft','0013_manualjournaldraft_archived_at')")
        if cur.fetchone()!=(2,):raise ValueError('QA seed migrations unavailable')
        from install_draft_authority import _sql_files
        import hashlib
        bundle=hashlib.sha256(b''.join(part.encode('utf-8') for part in _sql_files())).hexdigest()
        cur.execute('SELECT target_id::text,generation,bundle_sha256 FROM lajur_private.draft_installation WHERE singleton IS TRUE')
        if cur.fetchall()!=[(registry.target_id,registry.generation,bundle)]:raise ValueError('QA seed authority unavailable')
        cur.execute("SELECT count(*) FROM pg_catalog.pg_trigger WHERE tgrelid=pg_catalog.to_regclass('lajur_identity.django_runtime_manualjournaldraft') AND tgname='draft_audit_atomic' AND tgenabled='O' AND NOT tgisinternal")
        if cur.fetchone()!=(1,):raise ValueError('QA seed audit unavailable')
        for item in registry.bindings:
            cur.execute("""SELECT r.actor_id::text,r.company_id::text FROM lajur_private.principal_registry r
              JOIN pg_catalog.pg_roles p ON p.oid=r.principal_oid AND p.rolname=r.principal
              WHERE r.principal=%s""",(item.role,))
            if cur.fetchall()!=[(item.actor,item.company)]:raise ValueError('QA seed binding unavailable')


def seed_demo_identity(credentials):
    """Reconcile seed on an installed target, requiring postinstall proof."""
    from manual_pilot_trusted_source import load_server_registry,_assert_qa_registry
    from pilot_registry_installation import verify_recovery_proofs
    from phase_evidence import verify_postinstall
    import os
    registry=load_server_registry();_assert_qa_registry(registry)
    if verify_recovery_proofs(registry) is not True:raise ValueError('QA seed recovery proof unavailable')
    verify_postinstall(registry,dict(os.environ))
    _seed_verified(registry,credentials)


def seed_first(credentials_by_index):
    """First seed: two credentials follow the independently signed binding order."""
    from manual_pilot_trusted_source import load_server_registry,_assert_qa_registry
    from phase_evidence import verify_preinstall
    import os
    registry=load_server_registry();_assert_qa_registry(registry)
    verify_preinstall(registry,dict(os.environ))
    if type(credentials_by_index) is not tuple or len(credentials_by_index)!=len(registry.bindings):
        raise ValueError('QA seed credentials unavailable')
    credentials={b.actor:credentials_by_index[i] for i,b in enumerate(registry.bindings)}
    _seed_verified(registry,credentials)


def _seed_verified(registry,credentials):
    from django_runtime.models import User,Company,CompanyRole,Membership,HostedAdminAdmission
    bindings=registry.bindings
    if len(bindings)!=2 or len({b.actor for b in bindings})!=2 or len({b.company for b in bindings})!=2:
        raise ValueError('QA seed bindings unavailable')
    if type(credentials) is not dict or set(credentials)!={b.actor for b in bindings}:
        raise ValueError('QA seed credentials unavailable')
    if connection.in_atomic_block:raise ValueError('QA seed transaction unavailable')
    with transaction.atomic():
        _guard(registry)
        for index,b in enumerate(sorted(bindings,key=lambda entry:entry.company)):
            if str(UUID(b.actor))!=b.actor or str(UUID(b.company))!=b.company:raise ValueError('QA seed binding unavailable')
            pair=credentials[b.actor]
            if type(pair) is not tuple or len(pair)!=2:raise ValueError('QA seed credentials unavailable')
            email,password=pair
            if not isinstance(email,str) or not email or not isinstance(password,str) or len(password)<16:
                raise ValueError('QA seed credentials unavailable')
            email=User.objects.normalize_email(email).lower().strip()
            try:validate_email(email)
            except ValidationError:raise ValueError('QA seed credentials unavailable') from None
            user=User.objects.filter(pk=b.actor).first()
            if user is None:
                user=User.objects.create_user(id=b.actor,email=email,password=password,name='Admin Demo')
            elif user.email!=email or user.is_active is not True or not user.has_usable_password():
                raise ValueError('QA seed existing user mismatch')
            label='Demo Fiktif '+('A' if index==0 else 'B')
            company,created=Company.objects.get_or_create(id=b.company,defaults={
                'name':label,'storage_key':'qa-demo-'+b.company,'storage_backend':'postgresql','active':True})
            if (company.name,company.storage_key,company.storage_backend,company.active)!=(label,'qa-demo-'+b.company,'postgresql',True):
                raise ValueError('QA seed existing company mismatch')
            role,created=CompanyRole.objects.get_or_create(company=company,name='Owner Demo',defaults={
                'base_role':'owner','permissions':{'read':['accounting'],'write':['accounting']}})
            if role.base_role!='owner' or role.permissions!={'read':['accounting'],'write':['accounting']}:raise ValueError('QA seed role mismatch')
            member,created=Membership.objects.get_or_create(company=company,user=user,defaults={'role':role,'active':True})
            if member.role_id!=role.id or member.active is not True:raise ValueError('QA seed membership mismatch')
            admission,created=HostedAdminAdmission.objects.get_or_create(membership=member,defaults={'active':True})
            if admission.active is not True:raise ValueError('QA seed admission mismatch')
