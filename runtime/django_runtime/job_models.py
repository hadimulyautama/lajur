"""Central durable tenant-scoped jobs and offline transactional outbox."""

from __future__ import annotations

import uuid

from django.db import models
from django.utils import timezone


class DurableJob(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey("django_runtime.Company", on_delete=models.PROTECT)
    actor = models.ForeignKey("django_runtime.User", null=True, on_delete=models.PROTECT)
    kind = models.CharField(max_length=32)
    source = models.CharField(max_length=80)
    event = models.CharField(max_length=80)
    event_key = models.CharField(max_length=200)
    required_module = models.CharField(max_length=30, default="purchase")
    payload = models.JSONField(default=dict)
    state = models.CharField(max_length=20, default="pending")
    available_at = models.DateTimeField(default=timezone.now, db_index=True)
    attempts = models.PositiveIntegerField(default=0)
    max_attempts = models.PositiveIntegerField(default=8)
    lease_token = models.UUIDField(null=True)
    lease_expires_at = models.DateTimeField(null=True)
    last_error = models.CharField(max_length=100, default="")
    result = models.JSONField(default=dict)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["company", "source", "event", "event_key"], name="job_company_source_event_key"
            ),
            models.UniqueConstraint(fields=["company", "id"], name="job_company_id"),
            models.CheckConstraint(
                condition=models.Q(
                    state__in=[
                        "pending",
                        "leased",
                        "retry",
                        "blocked",
                        "waiting_approval",
                        "succeeded",
                        "dead",
                    ]
                ),
                name="job_state_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(kind__in=["purchase_schedule", "asset_depreciation", "outbox"]),
                name="job_kind_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(max_attempts__gte=1), name="job_attempt_limit_positive"
            ),
        ]
        indexes = [models.Index(fields=["company", "state", "available_at"], name="job_company_ready")]


class JobAttempt(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey("django_runtime.Company", on_delete=models.PROTECT)
    job = models.ForeignKey(DurableJob, on_delete=models.PROTECT)
    number = models.PositiveIntegerField()
    lease_token = models.UUIDField()
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True)
    state = models.CharField(max_length=24, default="leased")
    reason = models.CharField(max_length=100, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["company", "job", "number"], name="attempt_company_job_number")
        ]


class JobCursor(models.Model):
    company = models.ForeignKey("django_runtime.Company", null=True, on_delete=models.PROTECT)
    name = models.CharField(max_length=80)
    position = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["company", "name"], name="cursor_company_name"),
            models.UniqueConstraint(
                fields=["name"], condition=models.Q(company__isnull=True), name="cursor_global_name"
            ),
        ]


class OutboxEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey("django_runtime.Company", on_delete=models.PROTECT)
    job = models.OneToOneField(DurableJob, on_delete=models.PROTECT)
    actor = models.ForeignKey("django_runtime.User", null=True, on_delete=models.PROTECT)
    source = models.CharField(max_length=80)
    event = models.CharField(max_length=80)
    event_key = models.CharField(max_length=200)
    transport = models.CharField(max_length=40, default="local_inbox")
    payload = models.JSONField(default=dict)
    delivered_at = models.DateTimeField(null=True)
    delivery_result = models.JSONField(default=dict)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["company", "source", "event", "event_key"], name="outbox_company_source_event_key"
            ),
            models.UniqueConstraint(fields=["company", "id"], name="outbox_company_id"),
        ]


class LocalInbox(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey("django_runtime.Company", on_delete=models.PROTECT)
    outbox = models.OneToOneField(OutboxEvent, on_delete=models.PROTECT)
    recipient = models.ForeignKey("django_runtime.User", null=True, on_delete=models.PROTECT)
    content = models.JSONField(default=dict)
    created_at = models.DateTimeField(default=timezone.now)
    read_at = models.DateTimeField(null=True)
