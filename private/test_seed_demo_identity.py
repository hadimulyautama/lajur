"""Offline SQLite seed logic and fake guard; no PostgreSQL acceptance."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.conf import settings
settings.configure(SECRET_KEY='synthetic',INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','django_runtime'],
 AUTH_USER_MODEL='django_runtime.User',DATABASES={'default':{'ENGINE':'django.db.backends.sqlite3','NAME':':memory:'}},
 MIGRATION_MODULES={'django_runtime':None},USE_TZ=True,DEFAULT_AUTO_FIELD='django.db.models.BigAutoField')
import django
django.setup()
from django.core.management import call_command
call_command('migrate',run_syncdb=True,verbosity=0)
from django_runtime.models import User,Company,CompanyRole,Membership,HostedAdminAdmission
from django.db import IntegrityError
import seed_demo_identity as seed
import manual_pilot_trusted_source as trusted
import pilot_registry_installation as installation
import phase_evidence as phases

ACTORS=('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa','bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb')
COMPANIES=('cccccccc-cccc-4ccc-8ccc-cccccccccccc','dddddddd-dddd-4ddd-8ddd-dddddddddddd')
bindings=tuple(SimpleNamespace(actor=a,company=c,role='qa_'+str(i)) for i,(a,c) in enumerate(zip(ACTORS,COMPANIES)))
registry=SimpleNamespace(bindings=bindings)
credentials={ACTORS[0]:('admin-a@fixture.invalid','synthetic-password-a'),ACTORS[1]:('admin-b@fixture.invalid','synthetic-password-b')}


class Tests(unittest.TestCase):
    def setUp(self):
        for model in (HostedAdminAdmission,Membership,CompanyRole,Company,User):
            model.objects.all().delete()

    def test_idempotent_and_mismatch_rolls_back(self):
        with patch.object(trusted,'load_server_registry',return_value=registry),patch.object(trusted,'_assert_qa_registry'),patch.object(installation,'verify_recovery_proofs',return_value=True),patch.object(phases,'verify_postinstall'),patch.object(seed,'_guard'):
            seed.seed_demo_identity(credentials)
            hashes=list(User.objects.order_by('id').values_list('password',flat=True))
            seed.seed_demo_identity(credentials)
            self.assertEqual((User.objects.count(),Company.objects.count(),CompanyRole.objects.count(),
                              Membership.objects.count(),HostedAdminAdmission.objects.count()),(2,2,2,2,2))
            self.assertEqual(hashes,list(User.objects.order_by('id').values_list('password',flat=True)))
            broken=dict(credentials);broken[ACTORS[1]]=('other@fixture.invalid','synthetic-password-b')
            with self.assertRaises(ValueError):seed.seed_demo_identity(broken)
            self.assertEqual(User.objects.count(),2)

    def test_seeded_admin_can_edit_and_viewer_cannot(self):
        from hosted_profile.company_context import draft_access
        with patch.object(seed,'_guard'):
            seed._seed_verified(registry,credentials)
        for member in Membership.objects.select_related('role').all():
            self.assertEqual(draft_access(member),(True,True))
        company=Company.objects.order_by('id').first()
        viewer=User.objects.create_user(email='viewer@fixture.invalid',password='synthetic-viewer-password',name='Viewer')
        role=CompanyRole.objects.create(company=company,name='Viewer Fixture',base_role='viewer',permissions={'read':['accounting']})
        member=Membership.objects.create(company=company,user=viewer,role=role,active=True)
        self.assertEqual(draft_access(member),(True,False))

    def test_refuses_missing_target_proof(self):
        with patch.object(trusted,'load_server_registry',return_value=registry),patch.object(trusted,'_assert_qa_registry'),patch.object(installation,'verify_recovery_proofs',return_value=True),patch.object(phases,'verify_postinstall'):
            with self.assertRaises(ValueError):seed.seed_demo_identity(credentials)

    def test_second_user_conflict_rolls_back_first(self):
        conflicting={ACTORS[0]:('same@fixture.invalid','synthetic-password-a'),
                     ACTORS[1]:('same@fixture.invalid','synthetic-password-b')}
        with patch.object(trusted,'load_server_registry',return_value=registry),patch.object(trusted,'_assert_qa_registry'), \
             patch.object(installation,'verify_recovery_proofs',return_value=True),patch.object(phases,'verify_postinstall'),patch.object(seed,'_guard'):
            with self.assertRaises(IntegrityError):seed.seed_demo_identity(conflicting)
        self.assertEqual((User.objects.count(),Company.objects.count(),Membership.objects.count()),(0,0,0))

    def test_first_seed_requires_preproof_and_is_idempotent(self):
        pairs=tuple(credentials[b.actor] for b in bindings)
        with patch.object(trusted,'load_server_registry',return_value=registry),patch.object(trusted,'_assert_qa_registry'), \
             patch.object(phases,'verify_preinstall',side_effect=ValueError),patch.object(seed,'_guard'):
            with self.assertRaises(ValueError):seed.seed_first(pairs)
        self.assertEqual(User.objects.count(),0)
        with patch.object(trusted,'load_server_registry',return_value=registry),patch.object(trusted,'_assert_qa_registry'), \
             patch.object(phases,'verify_preinstall',return_value='synthetic'),patch.object(seed,'_guard'):
            seed.seed_first(pairs);seed.seed_first(pairs)
        self.assertEqual((User.objects.count(),Company.objects.count(),Membership.objects.count()),(2,2,2))

    def test_recovery_proof_required_before_target_or_writes(self):
        with patch.object(trusted,'load_server_registry',return_value=registry),patch.object(trusted,'_assert_qa_registry'), \
             patch.object(installation,'verify_recovery_proofs',return_value=False),patch.object(seed,'_guard') as guard:
            with self.assertRaises(ValueError):seed.seed_demo_identity(credentials)
            guard.assert_not_called()
        self.assertEqual(User.objects.count(),0)


if __name__=='__main__':unittest.main()
