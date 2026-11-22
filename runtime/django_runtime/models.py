from __future__ import annotations

import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone


class UserManager(BaseUserManager):
    def get_by_natural_key(self, email):
        return self.get(email__iexact=email.strip())

    def create_user(self, email, password=None, **extra):
        user = self.model(email=self.normalize_email(email).lower().strip(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, *args, **kwargs):
        raise ValidationError("Tidak ada peran global superuser; gunakan membership pemilik per perusahaan.")


class User(AbstractBaseUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, max_length=254)
    name = models.CharField(max_length=200)
    password = models.CharField(max_length=256)
    is_active = models.BooleanField(default=True)
    date_joined = models.DateTimeField(default=timezone.now)
    objects = UserManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]

    class Meta:
        constraints = [models.UniqueConstraint(Lower("email"), name="native_user_email_ci_unique")]

    def save(self, *args, **kwargs):
        self.email = self.email.lower().strip()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.email


class Company(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    storage_key = models.CharField(max_length=500, unique=True)
    storage_backend = models.CharField(
        max_length=20,
        choices=[("sqlite_fixture", "SQLite fixture"), ("postgresql", "PostgreSQL")],
        default="sqlite_fixture",
    )
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)


class CompanyRole(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    name = models.CharField(max_length=60)
    base_role = models.CharField(
        max_length=16, choices=[("owner", "Owner"), ("accountant", "Accountant"), ("viewer", "Viewer")]
    )
    permissions = models.JSONField(default=dict)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["company", "name"], name="native_role_company_name"),
            models.UniqueConstraint(fields=["company", "id"], name="native_role_company_id"),
            models.CheckConstraint(
                condition=models.Q(base_role__in=["owner", "accountant", "viewer"]),
                name="native_role_base_valid",
            ),
        ]


class Membership(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.PROTECT)
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    role = models.ForeignKey(CompanyRole, on_delete=models.PROTECT)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "company"], name="native_member_company_user")]

    def clean(self):
        if self.role_id and self.company_id and str(self.role.company_id) != str(self.company_id):
            raise ValidationError("Peran membership harus milik perusahaan yang sama.")

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)


class AuditEvent(models.Model):
    actor = models.ForeignKey(User, null=True, on_delete=models.PROTECT)
    company = models.ForeignKey(Company, null=True, on_delete=models.PROTECT)
    action = models.CharField(max_length=100)
    payload = models.JSONField(default=dict)
    created_at = models.DateTimeField(default=timezone.now)


class ManualJournalDraft(models.Model):
    """Nonposting work in progress, never a ledger document or journal."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT)
    date_text = models.CharField(max_length=10, blank=True, default='')
    description = models.CharField(max_length=500, blank=True, default='')
    lines = models.JSONField(default=list)
    revision = models.PositiveIntegerField(default=1)
    updated_at = models.DateTimeField(default=timezone.now)
    archived_at = models.DateTimeField(null=True, blank=True)


class LoginAttempt(models.Model):
    identity_hash = models.CharField(max_length=64, db_index=True)
    attempted_at = models.DateTimeField(default=timezone.now)


class CompanyCreationRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    key = models.CharField(max_length=100)
    request_hash = models.CharField(max_length=64)
    company = models.OneToOneField(Company, on_delete=models.PROTECT)
    status = models.CharField(
        max_length=16,
        default="pending",
        choices=[("pending", "Pending"), ("completed", "Completed"), ("failed", "Failed")],
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["actor", "key"], name="native_company_creation_actor_key")
        ]


class ConsoleCompanyBinding(models.Model):
    company = models.OneToOneField(Company, on_delete=models.PROTECT)
    console_id = models.PositiveIntegerField(unique=True)
    active = models.BooleanField(default=False)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(console_id__gte=1, console_id__lte=2147483647), name='console_company_id_range')]


class ConsoleUserBinding(models.Model):
    user = models.OneToOneField(User, on_delete=models.PROTECT)
    console_id = models.PositiveIntegerField(unique=True)
    active = models.BooleanField(default=False)

    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(console_id__gte=1, console_id__lte=2147483647), name='console_user_id_range')]


class HostedAdminAdmission(models.Model):
    # Admission is explicit and local to one membership; it is not an Owner role
    # or a replacement for the fresh authoritative Console product grant.
    membership = models.OneToOneField(Membership, on_delete=models.PROTECT)
    active = models.BooleanField(default=False)


# Register app models maintained in bounded domain modules.
from .api_models import ApiGrant  # noqa: E402,F401
from .company_profile_models import CompanyLogo, CompanyProfile, CompanyProfileVersion  # noqa: E402,F401
from .job_models import DurableJob, JobAttempt, JobCursor, LocalInbox, OutboxEvent  # noqa: E402,F401
