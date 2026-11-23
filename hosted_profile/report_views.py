"""Authenticated, nonposting Neraca Saldo for a verified reader only."""
from datetime import date
from django.http import HttpResponseRedirect
from django.utils.html import format_html, format_html_join
from django.views.decorators.http import require_GET
from .trial_balance_reader import read_for_session
from .views import page

@require_GET
def trial(request):
    if not request.user.is_authenticated:
        return HttpResponseRedirect('/login')
    if set(request.GET)-{'start','end'} or any(len(request.GET.getlist(k))!=1 for k in request.GET):
        from django.core.exceptions import PermissionDenied
        raise PermissionDenied
    today=date.today().isoformat()
    start=request.GET.get('start') or today[:7]+'-01'
    end=request.GET.get('end') or today
    rows=read_for_session(request,start,end)
    body=format_html_join('', '<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>',
        ((row['code'],row['name'],row['opening'],row['debit'],row['credit'],row['closing']) for row in rows))
    return page(format_html('<h1>Neraca Saldo</h1><p>Hanya jurnal terposting. Draf tidak termasuk.</p>'
        '<form method="get"><label>Dari <input type="date" name="start" value="{}" required></label>'
        '<label>Sampai <input type="date" name="end" value="{}" required></label><button>Tampilkan</button></form>'
        '<div role="region" aria-label="Tabel Neraca Saldo" tabindex="0" style="overflow-x:auto"><table><caption>Neraca Saldo</caption><thead><tr><th scope="col">Kode</th><th scope="col">Rekening</th>'
        '<th scope="col">Awal</th><th scope="col">Debit</th><th scope="col">Kredit</th><th scope="col">Akhir</th></tr>'
        '</thead><tbody>{}</tbody></table></div>',start,end,body))
