"""Draft-only runtime candidate; registration requires verified server registry."""
from types import SimpleNamespace
from django.conf import settings
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.http import HttpResponse, HttpResponseRedirect
from django.middleware.csrf import get_token
from django.utils.html import format_html, format_html_join
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from django_runtime import manual_drafts
import draft_form_helpers as old
from lajur.security import AccessDenied
import bound_draft_store as store

_registry = None


def _page(request,title,body,*,status=200):
    html=format_html('<!doctype html><html lang="id"><head><meta charset="utf-8">'
                     '<meta name="viewport" content="width=device-width,initial-scale=1">'
                     '<title>{}</title></head><body><main><nav><a href="/manual-drafts">Draf</a></nav>'
                     '<h1>{}</h1>{}</main></body></html>',title,title,body)
    response=HttpResponse(html,status=status);response['Cache-Control']='no-store'
    return response


def configure_registry(registry):
    global _registry
    if _registry is not None:
        raise PermissionDenied
    store._validate(registry)
    _registry = registry


def _company(request):
    if _registry is None:
        raise PermissionDenied
    # The identity Company lock is released before opening the bound connection.
    # The DB authority function must recheck current permission under its fence.
    try:
        with transaction.atomic():
            company, _ = manual_drafts._membership(request)
            company_id = str(company.pk)
    except AccessDenied:
        raise PermissionDenied from None
    if connection.in_atomic_block:
        raise PermissionDenied
    return company_id


def _record(row):
    return SimpleNamespace(pk=row[0], date_text=row[1], description=row[2], lines=row[3],
                           revision=row[4], updated_at=row[5], archived_at=row[6])


@csrf_protect
@require_http_methods(['GET', 'POST'])
def collection(request):
    company = _company(request)
    try:options = store.accounts(_registry, company)
    except store.DraftUnavailable:raise PermissionDenied from None
    try:
        if request.method == 'POST':
            try:
                result = store.change(_registry, company, 'create', payload=old._payload(request, options))
            except ValidationError as exc:
                return _page(request, 'Draf jurnal', old._form(request, '/manual-drafts',
                    old._draft_form_values(request), options, error=' '.join(exc.messages)), status=422)
            return HttpResponseRedirect('/manual-drafts/' + result[0])
        drafts = [_record(row) for row in store.list_drafts(_registry, company)]
    except store.DraftUnavailable:
        raise PermissionDenied from None
    items = format_html_join('', '<li><a href="/manual-drafts/{}">{}</a> (revisi {}; {})</li>',
                             ((d.pk, d.description or 'Draf tanpa keterangan', d.revision,
                               'Arsip' if d.archived_at else 'Aktif') for d in drafts))
    return _page(request, 'Draf jurnal', format_html('<p>Draf belum menjadi jurnal.</p><ul>{}</ul>{}',
        items, old._form(request, '/manual-drafts', {'lines': []}, options)))


@csrf_protect
@require_http_methods(['GET', 'POST'])
def detail(request, draft_id):
    company = _company(request)
    try:options = store.accounts(_registry, company)
    except store.DraftUnavailable:raise PermissionDenied from None
    try:
        draft = _record(store.get_draft(_registry, company, draft_id))
        path = '/manual-drafts/' + str(draft.pk)
        if request.method == 'POST':
            try:
                operation = old._single(request.POST, 'operation')
                revision = old._revision(request)
                if operation not in ('save', 'prepare_archive', 'archive', 'restore'):
                    raise ValidationError('Operasi tidak tersedia.')
                if operation == 'prepare_archive':
                    if draft.archived_at is not None or draft.revision != revision:
                        raise ValidationError('Draf berubah.')
                    confirmation = signing.dumps({'draft':str(draft.pk),'company':company,
                                                  'actor':str(request.user.pk),'revision':revision},
                                                 salt='lajur.draft.archive.fixture')
                    content = format_html(
                        '<p>Hapus draf {}? Draf akan dipindahkan ke arsip dan dapat dipulihkan; '
                        'jurnal dan saldo tidak berubah.</p>'
                        '<form method="post" action="{}"><input type="hidden" name="csrfmiddlewaretoken" value="{}">'
                        '<input type="hidden" name="revision" value="{}"><input type="hidden" name="confirmation" value="{}">'
                        '<button name="operation" value="archive">Ya, pindahkan ke arsip</button></form>'
                        '<a href="{}">Batal</a>',
                        draft.pk, path, get_token(request), revision, confirmation, path)
                    return _page(request, 'Hapus draf', content)
                if operation == 'archive':
                    try:
                        supplied = old._single(request.POST, 'confirmation')
                        confirmed = signing.loads(supplied, salt='lajur.draft.archive.fixture', max_age=600)
                        if confirmed != {'draft':str(draft.pk),'company':company,
                                         'actor':str(request.user.pk),'revision':revision}:
                            raise ValidationError('Konfirmasi tidak valid.')
                    except signing.BadSignature:
                        raise ValidationError('Konfirmasi tidak valid.') from None
                payload = old._payload(request, options) if operation == 'save' else None
                store.change(_registry, company, 'update' if operation == 'save' else operation,
                             draft_id=draft.pk, revision=revision, payload=payload)
                return HttpResponseRedirect(path)
            except (ValidationError, store.DraftConflict):
                return _page(request, 'Draf berubah',
                    format_html('<p role="alert">Draf tidak dapat disimpan. Muat ulang.</p><a href="{}">Muat ulang</a>', path), status=422)
        form = (format_html('<p>{}</p>', 'Draf ini sudah diarsipkan.') if draft.archived_at else
                old._form(request, path, {'date':draft.date_text,'description':draft.description,
                                          'lines':draft.lines}, options, revision=draft.revision))
        archive = format_html(
            '<form method="post" action="{}"><input type="hidden" name="csrfmiddlewaretoken" value="{}">'
            '<input type="hidden" name="revision" value="{}"><button name="operation" value="{}">{}</button></form>',
            path, get_token(request), draft.revision,
            'restore' if draft.archived_at else 'prepare_archive',
            'Pulihkan draf' if draft.archived_at else 'Hapus draf')
        return _page(request, 'Ubah draf', format_html('{}{}', form, archive))
    except store.DraftUnavailable:
        raise PermissionDenied from None
