"""Native company metadata; immutable versions and private logos preserve history."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class CompanyLogo(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey("Company", on_delete=models.PROTECT)
    content = models.BinaryField(max_length=1048576)
    content_type = models.CharField(max_length=32)
    sha256 = models.CharField(max_length=64)
    byte_length = models.PositiveIntegerField()
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        app_label = "django_runtime"
        constraints = [
            models.UniqueConstraint(fields=["company", "id"], name="native_logo_company_id"),
            models.CheckConstraint(
                condition=models.Q(
                    byte_length__gte=1,
                    byte_length__lte=1048576,
                    width__gte=1,
                    width__lte=3000,
                    height__gte=1,
                    height__lte=3000,
                ),
                name="native_logo_bounds",
            ),
            models.CheckConstraint(
                condition=models.Q(content_type__in=["image/png", "image/jpeg"]), name="native_logo_mime"
            ),
        ]


class CompanyProfile(models.Model):
    company = models.OneToOneField("Company", primary_key=True, on_delete=models.PROTECT)
    revision = models.PositiveIntegerField(default=0)
    name = models.CharField(max_length=200)
    email = models.EmailField(blank=True, max_length=254)
    phone = models.CharField(blank=True, max_length=40)
    billing_address = models.TextField(blank=True, max_length=2000)
    shipping_address = models.TextField(blank=True, max_length=2000)
    country = models.CharField(max_length=80, default="Indonesia")
    tax_number = models.CharField(blank=True, max_length=32)
    logo = models.ForeignKey(CompanyLogo, null=True, blank=True, on_delete=models.PROTECT)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        app_label = "django_runtime"


class CompanyProfileVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey("Company", on_delete=models.PROTECT)
    revision = models.PositiveIntegerField()
    snapshot = models.JSONField()
    logo = models.ForeignKey(CompanyLogo, null=True, blank=True, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    key = models.CharField(max_length=100)
    request_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        app_label = "django_runtime"
        constraints = [
            models.UniqueConstraint(fields=["company", "revision"], name="native_profile_company_revision"),
            models.UniqueConstraint(fields=["company", "actor", "key"], name="native_profile_actor_key"),
        ]
