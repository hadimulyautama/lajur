"""Unreleased draft routes in the existing hosted runtime; no ledger posting."""
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponseRedirect
from django.middleware.csrf import get_token
from django.utils.html import format_html, format_html_join
from django.views.decorators.http import require_GET, require_http_methods
from . import draft_store
from .views import page


@require_http_methods(['GET', 'POST'])
def collection(request):
    if not request.user.is_authenticated:
        return HttpResponseRedirect('/login')
    accounts, drafts = draft_store.list_for_editor(request)
    error, status, values = '', 200, {}
    if request.method == 'POST':
        expected = {'csrfmiddlewaretoken', 'date', 'description', 'debit_account', 'credit_account', 'amount'}
        if set(request.POST) != expected or any(len(request.POST.getlist(name)) != 1 for name in expected):
            raise PermissionDenied
        values = request.POST
        payload = {'date': values['date'], 'description': values['description'], 'lines': [
            {'account_id': values['debit_account'], 'debit': values['amount'], 'credit': '', 'description': ''},
            {'account_id': values['credit_account'], 'debit': '', 'credit': values['amount'], 'description': ''},
        ]}
        try:
            identity = draft_store.create(request, payload)
        except ValidationError:
            error, status = 'Draf tidak valid. Periksa rekening dan masukan Anda.', 422
        else:
            return HttpResponseRedirect('/manual-drafts/' + identity)
    def options(selected):
        return format_html_join('', '<option value="{}"{}>{} — {}</option>',
            ((ident, format_html(' selected="{}"', 'selected') if ident == selected else '', code, name) for ident, code, name in accounts))
    items = format_html_join('', '<li><a href="/manual-drafts/{}">{}</a> (revisi {})</li>',
                             ((row[0], row[2] or 'Draf tanpa keterangan', row[3]) for row in drafts))
    return page(format_html('<h1>Draf jurnal</h1><p>Draf belum diposting.</p><p role="alert">{}</p><ul>{}</ul>'
        '<form method="post"><input type="hidden" name="csrfmiddlewaretoken" value="{}">'
        '<label>Tanggal <input name="date" type="date" value="{}" required></label>'
        '<label>Keterangan <input name="description" maxlength="500" value="{}"></label>'
        '<label>Rekening debit <select name="debit_account" required>{}</select></label>'
        '<label>Rekening kredit <select name="credit_account" required>{}</select></label>'
        '<label>Nominal <input name="amount" value="{}" required inputmode="decimal"></label>'
        '<button>Simpan draf</button></form>', error, items, get_token(request), values.get('date', ''),
        values.get('description', ''), options(values.get('debit_account')), options(values.get('credit_account')),
        values.get('amount', '')), status)


@require_GET
def detail(request, draft_id):
    if not request.user.is_authenticated:
        return HttpResponseRedirect('/login')
    row = draft_store.open_for_editor(request, draft_id)
    return page(format_html('<h1>Draf jurnal</h1><p>Draf belum diposting.</p><p>{}</p><p>{}</p>'
                            '<a href="/manual-drafts">Kembali ke draf</a>', row[1], row[2]))
