"""Unregistered local candidate. Draft writes never create ledger postings."""
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone
from hosted_request_binding import require_binding
from .models import AuditEvent, Company, HostedAdminAdmission, ManualJournalDraft, Membership


def _payload(value):
    if type(value) is not dict or set(value) != {'date', 'description', 'lines'}:
        raise ValidationError('Draf tidak valid.')
    date, description, lines = value['date'], value['description'], value['lines']
    if type(date) is not str or len(date) > 10 or type(description) is not str or len(description) > 500:
        raise ValidationError('Draf tidak valid.')
    if type(lines) is not list or len(lines) > 50:
        raise ValidationError('Draf tidak valid.')
    for line in lines:
        if type(line) is not dict or set(line) != {'account_id', 'debit', 'credit', 'description'}:
            raise ValidationError('Draf tidak valid.')
        if any(type(line[k]) is not str or len(line[k]) > limit for k, limit in
               (('account_id', 200), ('debit', 32), ('credit', 32), ('description', 300))):
            raise ValidationError('Draf tidak valid.')
    return date, description, lines


def _membership(request):
    """Must run inside atomic after locking the selected Company row."""
    user = getattr(request, 'user', None)
    member = getattr(request, 'company_membership', None)
    if user is None or not user.is_authenticated or member is None:
        raise PermissionDenied
    binding = require_binding(member.company_id)
    if binding.user_id != str(user.pk) or binding.company_id != str(member.company_id):
        raise PermissionDenied
    company = Company.objects.select_for_update().filter(pk=member.company_id, active=True).first()
    if company is None:
        raise PermissionDenied
    fresh = Membership.objects.select_related('user', 'role').filter(
        pk=member.pk, company=company, user_id=user.pk, active=True,
        user__is_active=True, role__company=company).first()
    if fresh is None or fresh.role.base_role not in {'owner', 'accountant'}:
        raise PermissionDenied
    if fresh.role.base_role == 'accountant' and not HostedAdminAdmission.objects.filter(membership=fresh, active=True).exists():
        raise PermissionDenied
    permissions = fresh.role.permissions
    writes = permissions.get('write') if type(permissions) is dict else None
    if type(writes) is not list or not all(type(x) is str for x in writes) or not ({'*', 'accounting'} & set(writes)):
        raise PermissionDenied
    return company, fresh.user


def save(request, payload, *, draft_id=None, expected_revision=None):
    date, description, lines = _payload(payload)
    with transaction.atomic():
        company, user = _membership(request)
        if draft_id is None:
            if expected_revision is not None:
                raise ValidationError('Revisi draf tidak valid.')
            draft = ManualJournalDraft(company=company, created_by=user)
            action = 'manual_draft.created'
        else:
            try:
                draft_id = UUID(str(draft_id))
            except (ValueError, TypeError, AttributeError):
                raise PermissionDenied from None
            draft = ManualJournalDraft.objects.select_for_update().filter(pk=draft_id, company=company).first()
            if draft is None:
                raise PermissionDenied
            if draft.archived_at is not None:
                raise ValidationError('Draf sudah diarsipkan.')
            if type(expected_revision) is not int or draft.revision != expected_revision:
                raise ValidationError('Draf berubah. Muat ulang sebelum menyimpan.')
            draft.revision += 1
            action = 'manual_draft.updated'
        draft.date_text, draft.description, draft.lines = date, description, lines
        draft.updated_at = timezone.now()
        draft.save()
        AuditEvent.objects.create(company=company, actor=user, action=action,
                                  payload={'draft_id':str(draft.pk), 'revision':draft.revision})
        return draft


def archive(request, draft_id, expected_revision):
    """Archive only a draft; journal records are never changed."""
    with transaction.atomic():
        company, user = _membership(request)
        try:
            draft_id = UUID(str(draft_id))
        except (ValueError, TypeError, AttributeError):
            raise PermissionDenied from None
        draft = ManualJournalDraft.objects.select_for_update().filter(pk=draft_id, company=company).first()
        if draft is None:
            raise PermissionDenied
        if type(expected_revision) is not int or draft.revision != expected_revision:
            raise ValidationError('Draf berubah. Muat ulang sebelum mengarsipkan.')
        if draft.archived_at is not None:
            raise ValidationError('Draf sudah diarsipkan.')
        draft.archived_at = timezone.now()
        draft.updated_at = draft.archived_at
        draft.revision += 1
        draft.save(update_fields=['archived_at', 'updated_at', 'revision'])
        AuditEvent.objects.create(company=company, actor=user, action='manual_draft.archived',
                                  payload={'draft_id':str(draft.pk), 'revision':draft.revision})
        return draft


def remove(request, draft_id, expected_revision):
    with transaction.atomic():
        company, user = _membership(request)
        try:
            draft_id = UUID(str(draft_id))
        except (ValueError, TypeError, AttributeError):
            raise PermissionDenied from None
        draft = ManualJournalDraft.objects.select_for_update().filter(pk=draft_id, company=company).first()
        if draft is None:
            raise PermissionDenied
        if type(expected_revision) is not int or draft.revision != expected_revision:
            raise ValidationError('Draf berubah. Muat ulang sebelum menghapus.')
        AuditEvent.objects.create(company=company, actor=user, action='manual_draft.deleted',
                                  payload={'draft_id':str(draft.pk), 'revision':draft.revision})
        draft.delete()
