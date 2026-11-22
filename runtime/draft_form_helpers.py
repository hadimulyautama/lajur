from django.core.exceptions import ValidationError
from django.middleware.csrf import get_token
from django.utils.html import format_html, format_html_join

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
