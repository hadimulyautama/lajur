"""Narrow HTML draft interface; never posts a journal."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import HttpResponse, HttpResponseRedirect
from django.middleware.csrf import get_token
from django.utils.html import format_html, format_html_join
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods

from lajur.security import AccessDenied
from . import manual_drafts
from .models import ManualJournalDraft



def _account_options(request):
    """Fetch only scoped active accounts through the existing standalone fence."""
    from lajur.db import transaction as ledger_transaction
    from lajur.shared_ledger_scoped import AuthorityFencedConnection
    from .standalone_manual_fence_review import StandaloneManualFence
    from .standalone_manual_bridge import validate_locked
    from .store import open_ledger
    member = getattr(request, 'company_membership', None)
    if member is None:
        raise PermissionDenied
    conn = None
    try:
        conn = open_ledger(member.company)
        if type(conn) is not AuthorityFencedConnection or type(getattr(conn, '_authority_fence', None)) is not StandaloneManualFence:
            raise PermissionDenied
        with ledger_transaction(conn):
            validate_locked(conn, request, member)
            rows = conn.execute('SELECT id, code, name FROM accounts WHERE active=1 ORDER BY code LIMIT 501').fetchall()
            if len(rows) > 500:
                raise PermissionDenied
            options = []
            for row in rows:
                account, code, name = row
                if not all(isinstance(value,str) and value for value in (account,code,name)):
                    raise PermissionDenied
                options.append((account, code + ' — ' + name))
            return options
    except Exception:
        raise PermissionDenied from None
    finally:
        if conn is not None:
            conn.close()

def _single(form, name):
    values = form.getlist(name)
    if len(values) != 1:
        raise ValidationError('Isian tidak valid.')
    return values[0]


def _payload(request, options):
    fields = ('account_id', 'debit', 'credit', 'line_description')
    columns = [request.POST.getlist(field) for field in fields]
    if not columns[0] or len(columns[0]) > 50 or len({len(column) for column in columns}) != 1:
        raise ValidationError('Baris draf tidak valid.')
    lines = [dict(account_id=a, debit=d, credit=c, description=note)
             for a, d, c, note in zip(*columns) if any((a, d, c, note))]
    allowed = {account for account, _ in options}
    if any(line['account_id'] not in allowed for line in lines):
        raise ValidationError('Pilih akun yang tersedia untuk perusahaan ini.')
    return {'date': _single(request.POST, 'date'),
            'description': _single(request.POST, 'description'), 'lines': lines}


def _revision(request):
    value = _single(request.POST, 'revision')
    if not value.isascii() or not value.isdigit() or len(value) > 10 or int(value) < 1:
        raise ValidationError('Revisi draf tidak valid.')
    return int(value)


def _page(request, title, body, *, status=200):
    html = format_html('<!doctype html><html lang="id"><head><meta charset="utf-8">'
                       '<meta name="viewport" content="width=device-width,initial-scale=1">'
                       '<title>{}</title></head><body><main><nav><a href="/documents?kind=manual">Jurnal umum</a> · <a href="/manual-drafts">Draf</a></nav><h1>{}</h1>{}</main></body></html>',
                       title, title, body)
    response = HttpResponse(html, status=status)
    response['Cache-Control'] = 'no-store'
    return response


def _form(request, action, payload, options, revision=None, error=''):
    token = get_token(request)
    rev = format_html('<input type="hidden" name="revision" value="{}"><input type="hidden" name="operation" value="save">', revision) if revision is not None else ''
    lines = list(payload.get('lines', []))
    while len(lines) < 2:
        lines.append({})
    if len(lines) < 50 and any(lines[-1].values()):
        lines.append({})
    def select(account):
        choices = format_html_join('', '{}',
            ((format_html('<option value="{}" selected>{}</option>', key, label) if key == account
              else format_html('<option value="{}">{}</option>', key, label),) for key, label in options))
        return format_html('<select name="account_id"><option value="">Pilih akun</option>{}</select>', choices)
    rows = format_html_join('', '<fieldset><legend>Baris {}</legend>'
        '<label>Akun {}</label>'
        '<label>Debit <input name="debit" inputmode="decimal" value="{}" maxlength="32"></label>'
        '<label>Kredit <input name="credit" inputmode="decimal" value="{}" maxlength="32"></label>'
        '<label>Keterangan baris <input name="line_description" value="{}" maxlength="300"></label></fieldset>',
        ((index, select(line.get('account_id','')), line.get('debit',''), line.get('credit',''), line.get('description',''))
         for index, line in enumerate(lines, 1)))
    return format_html('<p role="alert">{}</p><form method="post" action="{}">'
        '<input type="hidden" name="csrfmiddlewaretoken" value="{}">{}'
        '<label for="date">Tanggal</label><input id="date" name="date" value="{}" maxlength="10">'
        '<label for="description">Keterangan</label><input id="description" name="description" value="{}" maxlength="500">'
        '{}<button type="submit">Simpan draf</button></form>',
        error, action, token, rev, payload.get('date',''), payload.get('description',''), rows)


def _draft_form_values(request):
    columns = [request.POST.getlist(field) for field in ('account_id','debit','credit','line_description')]
    return {'date': request.POST.get('date',''), 'description': request.POST.get('description',''),
            'lines': [dict(account_id=a, debit=d, credit=c, description=note)
                      for a,d,c,note in zip(*columns)]}


def _read_company(request):
    try:
        return manual_drafts._membership(request)[0]
    except AccessDenied:
        raise PermissionDenied from None


@csrf_protect
@require_http_methods(['GET', 'POST'])
def collection(request):
    options = _account_options(request)
    if request.method == 'POST':
        try:
            draft = manual_drafts.save(request, _payload(request, options))
        except AccessDenied:
            raise PermissionDenied from None
        except ValidationError as exc:
            values = _draft_form_values(request)
            return _page(request, 'Draf jurnal', _form(request, '/manual-drafts', values, options, error=' '.join(exc.messages)), status=422)
        return HttpResponseRedirect('/manual-drafts/' + str(draft.pk))
    with transaction.atomic():
        company = _read_company(request)
        drafts = list(ManualJournalDraft.objects.filter(company=company).order_by('-updated_at')[:100])
    items = format_html_join('', '<li><a href="/manual-drafts/{}">{}</a> (revisi {}; {})</li>',
                             ((d.pk, d.description or 'Draf tanpa keterangan', d.revision, 'Arsip' if d.archived_at else 'Aktif') for d in drafts))
    body = format_html('<p>Draf belum menjadi jurnal.</p><ul>{}</ul>{}', items,
                       _form(request, '/manual-drafts', {'lines': []}, options))
    return _page(request, 'Draf jurnal', body)


@csrf_protect
@require_http_methods(['GET', 'POST'])
def detail(request, draft_id):
    options = _account_options(request)
    with transaction.atomic():
        company = _read_company(request)
        draft = ManualJournalDraft.objects.filter(company=company, pk=draft_id).first()
        if draft is None:
            raise PermissionDenied
        if request.method == 'POST':
            operation = ''
            try:
                operation = _single(request.POST, 'operation')
                revision = _revision(request)
                if operation == 'archive':
                    manual_drafts.archive(request, draft_id, revision)
                    return HttpResponseRedirect('/manual-drafts/' + str(draft.pk))
                if operation == 'delete':
                    manual_drafts.remove(request, draft_id, revision)
                    return HttpResponseRedirect('/manual-drafts')
                if operation != 'save':
                    raise ValidationError('Operasi tidak valid.')
                draft = manual_drafts.save(request, _payload(request, options), draft_id=draft_id, expected_revision=revision)
                return HttpResponseRedirect('/manual-drafts/' + str(draft.pk))
            except AccessDenied:
                raise PermissionDenied from None
            except ValidationError as exc:
                if operation in ('archive', 'delete'):
                    return _page(request, 'Draf berubah', format_html('<p role="alert">{}</p><a href="{}">Muat ulang draf</a>', ' '.join(exc.messages), '/manual-drafts/' + str(draft.pk)), status=422)
                values = _draft_form_values(request)
                return _page(request, 'Ubah draf', _form(request, '/manual-drafts/' + str(draft.pk), values, options,
                                                       revision=request.POST.get('revision', ''), error=' '.join(exc.messages)), status=422)
        payload = {'date':draft.date_text, 'description':draft.description,
                   'lines':draft.lines}
        path = '/manual-drafts/' + str(draft.pk)
        form = (format_html('<p>{}</p>', 'Draf ini sudah diarsipkan dan tidak dapat diubah.') if draft.archived_at
                else _form(request, path, payload, options, revision=draft.revision))
        archive = ('' if draft.archived_at else format_html(
            '<form method="post" action="{}"><input type="hidden" name="csrfmiddlewaretoken" value="{}">'
            '<input type="hidden" name="revision" value="{}">'
            '<button name="operation" value="archive" type="submit">Arsipkan draf</button></form>',
            path, get_token(request), draft.revision))
        delete = format_html('<form method="post" action="{}"><input type="hidden" name="csrfmiddlewaretoken" value="{}">'
                             '<input type="hidden" name="revision" value="{}">'
                             '<button name="operation" value="delete" type="submit">Hapus draf</button></form>',
                             path, get_token(request), draft.revision)
        return _page(request, 'Ubah draf', format_html('{}{}{}', form, archive, delete))
