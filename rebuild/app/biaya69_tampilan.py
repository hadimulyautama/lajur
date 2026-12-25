"""Expense presentation primitives; links navigate and helpers never access data.

All money arguments use the existing journal minor-unit formatter. Styling is
scoped to expense surfaces and consumes the shell's light/dark theme tokens.
"""
from html import escape
import os

from .kas_bank import rupiah


_ICON_PATHS = {
    'document': '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h5"/>',
    'plus': '<path d="M12 5v14M5 12h14"/>',
    'edit': '<path d="m16 3 5 5-12 12-6 1 1-6zM14 5l5 5"/>',
    'trash': '<path d="M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7"/>',
    'copy': '<rect x="8" y="8" width="13" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/>',
    'pay': '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18M7 15h3"/>',
    'history': '<path d="M3 11a9 9 0 1 1 2.6 7M3 4v7h7M12 7v5l3 2"/>',
    'more': '<circle cx="5" cy="12" r="1"/><circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/>',
    'chevron': '<path d="m9 5 7 7-7 7"/>',
    'recurring': '<path d="M20 7h-7M20 7V1M4 17h7M4 17v6M5 7a8 8 0 0 1 13-2l2 2M19 17a8 8 0 0 1-13 2l-2-2"/>',
    'search': '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m16 16 5 5"/>',
    'filter': '<path d="M4 5h16l-6 7v7l-4 2v-9z"/>',
    'check': '<path d="m5 12 4 4L19 6"/>',
    'clock': '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    'close': '<path d="m6 6 12 12M6 18 18 6"/>',
}
_ICON_ALIASES = {'add': 'plus', 'receipt': 'document', 'delete': 'trash',
                 'duplicate': 'copy', 'wallet': 'pay', 'repeat': 'recurring',
                 'arrow': 'chevron'}


def icon(name):
    """Return a decorative, closed-set SVG; caller supplies visible link text."""
    if not isinstance(name, str):
        return ''
    key = _ICON_ALIASES.get(name, name)
    paths = _ICON_PATHS.get(key)
    if paths is None:
        return ''
    return ('<svg class="biaya-icon" width="18" height="18" viewBox="0 0 24 24" '
            'fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
            'stroke-linejoin="round" aria-hidden="true" focusable="false">' + paths + '</svg>')


def tabs(active='biaya'):
    """Existing GET destinations; current page proves its own availability."""
    if active not in ('biaya', 'berulang', 'dimuka'):
        raise ValueError('Halaman Biaya tidak dikenal.')
    links = []
    for key, url, label, glyph, flag in (
            ('biaya', '/biaya', 'Biaya', 'document', None),
            ('berulang', '/biaya/berulang', 'Biaya Berulang', 'recurring', 'LAJUR_BIAYA_BERULANG_ENABLED'),
            ('dimuka', '/biaya-dibayar-di-muka', 'Dibayar di Muka', 'clock', 'LAJUR_BIAYA_DIMUKA_ENABLED')):
        if flag and key != active and os.environ.get(flag) != '1':
            continue
        current = ' aria-current="page"' if key == active else ''
        links.append('<a href="' + url + '"' + current + '>' + icon(glyph)
                     + '<span>' + label + '</span></a>')
    return '<nav class="biaya-module-nav" aria-label="Halaman Biaya">' + ''.join(links) + '</nav>'


def badge(label, kind='neutral'):
    """Status is conveyed by escaped text as well as a restrained semantic tint."""
    aliases = {'paid': 'success', 'partial': 'warning', 'unpaid': 'warning',
               'draft': 'neutral', 'deleted': 'danger'}
    safe_kind = aliases.get(kind, kind) if isinstance(kind, str) else 'neutral'
    if safe_kind not in ('neutral', 'success', 'warning', 'danger', 'info'):
        safe_kind = 'neutral'
    return ('<span class="biaya-status biaya-status--' + safe_kind + '">'
            + escape(str(label)) + '</span>')


def metrics(total, paid, remaining):
    """Render document values in minor units, or placeholders before data loads."""
    cells = []
    for key, label, value in (('total', 'Total biaya', total),
                              ('paid', 'Sudah dibayar', paid),
                              ('remaining', 'Sisa pembayaran', remaining)):
        amount = '—' if value is None else rupiah(value)
        cells.append('<div class="biaya-metric biaya-metric--' + key + '"><dt>'
                     + label + '</dt><dd>' + escape(amount) + '</dd></div>')
    return '<dl class="biaya-metrics" aria-label="Ringkasan pembayaran biaya">' + ''.join(cells) + '</dl>'


def transaction_table(rows=None,*,limit=50,group_months=True):
    """One paged table serves desktop and compact mobile; never sort/fetch here."""
    from . import daftar_transaksi_mobile as mobile
    from .tampilan_tanggal import tanggal_tampil
    if limit not in(10,20,50,100):raise ValueError('Batas daftar biaya tidak valid.')
    e=lambda value:escape(str(value),quote=True)
    body='';previous=None
    for ident,number,day,ref,count,total,posted,people,paid,remaining,*origin in(rows or())[:limit]:
        state='Draf'if not posted else'Lunas'if remaining==0 else'Dibayar sebagian'if paid>0 else'Belum dibayar'
        kind='neutral'if not posted else'success'if remaining==0 else'warning'
        marker='Berulang'if origin and origin[0]else'Sekali'
        url='/biaya/dokumen/'+str(ident)
        cells=[('<a class="biaya-number" href="'+e(url)+'">'+e(number)+'</a><small>'+str(count)+' item · '+badge(marker,'info'if marker=='Berulang'else'neutral')+'</small>',{'data-label':'Nomor'}),
               (e(tanggal_tampil(day)),{'data-label':'Tanggal'}),(e(people),{'data-label':'Penerima'}),(e(ref or'—'),{'data-label':'Referensi'})]
        cells.extend((rupiah(value)if posted else'—',{'class':'biaya-money','data-label':label})for label,value in zip(('Jumlah','Dibayar','Sisa'),(total,paid,remaining)))
        cells.append((badge(state,kind),{'data-label':'Status'}))
        key,label=mobile.month(day)
        if group_months and key!=previous:body+=mobile.heading(day,8)
        previous=key
        body+=mobile.row(cells,day=day,url=url,number=number,party=people,amount=rupiah(total)if posted else'Belum diposting',status=state,status_kind=kind,marker=marker+' · '+str(count)+' item',balance='Sisa '+rupiah(remaining)if posted and remaining>0 else'')
    if rows is None:body='<tr data-list-decoration="loading"><td colspan="8" role="status">Memuat biaya…</td></tr>'
    elif rows==[]:body='<tr><td colspan="8">Tidak ada biaya yang sesuai filter.</td></tr>'
    headers=''.join('<th scope="col">'+label+'</th>'for label in('Nomor','Tanggal','Penerima','Referensi','Jumlah','Dibayar','Sisa','Status'))
    return mobile.STYLE+'<section class="panel biaya-list-panel"><div class="table-wrap" tabindex="0" aria-label="Daftar biaya"><table class="biaya-table biaya-responsive-table" data-transaction-list data-list-primary><thead><tr>'+headers+'</tr></thead><tbody>'+body+'</tbody></table></div></section>'+mobile.SCRIPT


STYLES = '''<style>
/* Expense-only tokens inherit the established light/dark shell palette. */
@media screen and (min-width:761px){
 .biaya-surface .biaya-list-panel table.biaya-table[data-transaction-list]{min-width:1320px;table-layout:auto}
 .biaya-surface .biaya-list-panel table[data-transaction-list] :is(th,td){overflow-wrap:normal;word-break:normal}
 .biaya-surface .biaya-list-panel table[data-transaction-list] :is(th,td):nth-child(1){min-width:180px}
 .biaya-surface .biaya-list-panel table[data-transaction-list] :is(th,td):nth-child(2){min-width:120px;white-space:nowrap}
 .biaya-surface .biaya-list-panel table[data-transaction-list] :is(th,td):nth-child(3){min-width:210px;max-width:320px}
 .biaya-surface .biaya-list-panel table[data-transaction-list] :is(th,td):nth-child(4){min-width:180px;max-width:300px;overflow-wrap:anywhere}
 .biaya-surface .biaya-list-panel table[data-transaction-list] :is(th,td):nth-child(n+5){min-width:160px;white-space:nowrap}
 .biaya-surface .biaya-list-panel table[data-transaction-list] :is(.biaya-number,.biaya-status),.biaya-surface .biaya-list-panel table[data-transaction-list] td:first-child small{white-space:nowrap;overflow-wrap:normal}
}

.biaya-surface,.biaya-editor,.expense-review{--biaya-danger:#9b2929;--biaya-danger-bg:#fff0ee;--biaya-success:#20563d;--biaya-success-bg:#eaf3ec;--biaya-warning:#755111;--biaya-warning-bg:#fff6de;--biaya-info:#285371;--biaya-info-bg:#edf4fa;min-width:0;color:var(--ink,#1b3027)}
html[data-theme=dark] :is(.biaya-surface,.biaya-editor,.expense-review){--biaya-danger:#f8b4a4;--biaya-danger-bg:#3d2822;--biaya-success:#b1e2c1;--biaya-success-bg:#253e32;--biaya-warning:#f4d68f;--biaya-warning-bg:#3a3424;--biaya-info:#b6d8f3;--biaya-info-bg:#243641}
.biaya-surface [hidden],.biaya-editor [hidden]{display:none!important}
.biaya-surface :is(h2,h3,h4,p,td,th,dt,dd,li),.biaya-editor :is(h2,h3,h4,p,dt,dd,legend),.expense-review :is(h2,h3,h4,p,dt,dd){overflow-wrap:anywhere}
.biaya-icon{display:inline-block;flex:none;vertical-align:middle;pointer-events:none}
.biaya-module-nav{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 24px;padding:0 0 12px;border-bottom:1px solid var(--line,#d4dfd7)}
.biaya-module-nav a{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:10px 16px;border-radius:9px;border:1px solid transparent;color:var(--muted,#53665b);font-size:14px;font-weight:650;text-decoration:none}
.biaya-module-nav a:hover{background:var(--soft,#edf3ee);color:var(--link,#245f47)}
.biaya-module-nav a[aria-current=page]{background:var(--soft,#edf3ee);border-color:var(--line,#d4dfd7);color:var(--ink,#1b3027);font-weight:750}
.biaya-surface :is(.biaya-page-header,.biaya-section-header){display:flex;align-items:flex-start;justify-content:space-between;gap:20px;flex-wrap:wrap;margin:0 0 20px}
.biaya-surface .biaya-page-header h2{font-size:25px;line-height:1.25;margin:0 0 8px;letter-spacing:-.025em}
.biaya-surface .biaya-page-header p{margin:6px 0;color:var(--muted,#53665b);font-size:14px}
.biaya-surface :is(.biaya-toolbar,.biaya-actions){display:flex;align-items:center;gap:8px;flex-wrap:wrap;min-width:0}
.biaya-surface :is(.biaya-toolbar,.biaya-actions) :is(a,button,summary),.biaya-editor .biaya-item-actions button{display:inline-flex;align-items:center;justify-content:center;gap:7px;min-height:44px;padding:10px 13px;border-radius:9px;font-weight:650;line-height:1.4;text-decoration:none}
.biaya-surface .biaya-action{background:var(--primary,#1d5947);color:var(--on-primary,#fff);border:1px solid var(--primary,#1d5947)}
.biaya-surface :is(.biaya-secondary,.biaya-toolbar>summary){background:var(--surface,#fff);color:var(--link,#245f47);border:1px solid var(--line,#d4dfd7)}
.biaya-surface .biaya-danger{background:var(--biaya-danger-bg);color:var(--biaya-danger);border:1px solid currentColor}
.biaya-surface .biaya-menu{position:relative;min-width:0}
.biaya-surface .biaya-menu>summary{cursor:pointer;list-style:none}
.biaya-surface .biaya-menu>summary::-webkit-details-marker{display:none}
.biaya-surface .biaya-menu-items{position:absolute;z-index:12;right:0;top:calc(100% + 6px);min-width:180px;max-width:calc(100vw - 48px);padding:7px;border:1px solid var(--line,#d4dfd7);border-radius:10px;background:var(--surface,#fff);box-shadow:0 10px 24px #0002}
.biaya-surface .biaya-menu-items>a{display:flex;justify-content:flex-start;width:100%;text-decoration:none}
.biaya-surface .biaya-menu-items>a:hover{background:var(--soft,#edf3ee)}
.biaya-surface .biaya-status{display:inline-flex;align-items:center;min-height:28px;max-width:100%;border:1px solid var(--line,#d4dfd7);border-radius:999px;padding:4px 10px;font-size:12px;line-height:1.45;font-weight:750;background:var(--soft,#edf3ee);color:var(--ink,#1b3027);vertical-align:middle}
.biaya-surface .biaya-status--success{background:var(--biaya-success-bg);color:var(--biaya-success);border-color:transparent}
.biaya-surface .biaya-status--warning{background:var(--biaya-warning-bg);color:var(--biaya-warning);border-color:transparent}
.biaya-surface .biaya-status--danger{background:var(--biaya-danger-bg);color:var(--biaya-danger);border-color:transparent}
.biaya-surface .biaya-status--info{background:var(--biaya-info-bg);color:var(--biaya-info);border-color:transparent}
.biaya-surface .biaya-metrics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin:20px 0 24px}
.biaya-surface .biaya-metric{padding:17px 18px;background:var(--soft,#edf3ee);border:1px solid var(--line,#d4dfd7);border-radius:11px;min-width:0}
.biaya-surface .biaya-metric dt{color:var(--muted,#53665b);font-size:13px;font-weight:600;margin:0 0 5px}
.biaya-surface .biaya-metric dd{color:var(--ink,#1b3027);font-size:clamp(18px,1.7vw,25px);font-weight:750;font-variant-numeric:tabular-nums;line-height:1.3;margin:0;overflow-wrap:anywhere}
.biaya-surface .biaya-metric--remaining{border-color:var(--link,#245f47)}
.biaya-surface .biaya-filters{display:flex;align-items:flex-end;gap:12px;flex-wrap:wrap;margin:0 0 20px}
.biaya-surface .biaya-filters>label{margin:0;min-width:150px;flex:1}
.biaya-surface .biaya-filters>label:first-child{flex:2;min-width:220px}
.biaya-surface .biaya-filters :is(input,select){margin-top:6px}
.biaya-surface .biaya-filters button{flex:none;min-height:46px}
.biaya-surface .biaya-table{width:100%;border-collapse:collapse;min-width:680px;font-size:14px}
.biaya-surface .biaya-table :is(th,td){padding:13px 12px;vertical-align:top;border-color:var(--line,#d4dfd7)}
.biaya-surface .biaya-table th{font-size:12px;color:var(--muted,#53665b);font-weight:750}
.biaya-surface .biaya-table td{color:var(--ink,#1b3027)}
.biaya-surface .biaya-table :is(.biaya-money,.biaya-numeric){text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.biaya-surface .biaya-table .biaya-date{white-space:nowrap}
.biaya-surface .biaya-table .biaya-number{font-weight:750;text-decoration:underline;text-underline-offset:3px}
.biaya-surface .biaya-table td:first-child small{display:block;margin-top:4px}
.biaya-surface .biaya-table td[data-label="Tanggal"]{white-space:nowrap}
.biaya-surface .biaya-table .biaya-cell-note{display:block;font-size:12px;color:var(--muted,#53665b);margin-top:4px}
.biaya-surface .biaya-section-header{align-items:center;margin:0 0 14px;gap:12px}
.biaya-surface .biaya-section-header :is(h2,h3){margin:0}
.biaya-surface .biaya-card{min-width:0;border:1px solid var(--line,#d4dfd7);border-radius:11px;background:var(--surface,#fff);padding:18px;margin:0 0 14px}
.biaya-surface .biaya-card dl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin:14px 0 0}
.biaya-surface .biaya-card dt{font-size:12px;color:var(--muted,#53665b)}
.biaya-surface .biaya-card dd{margin:3px 0 0;font-weight:650;font-variant-numeric:tabular-nums}
.biaya-surface .biaya-history{margin:22px 0 0;padding:0;border-top:1px solid var(--line,#d4dfd7);border-bottom:1px solid var(--line,#d4dfd7);border-radius:0;box-shadow:none}
.biaya-surface .biaya-history>summary{display:flex;align-items:center;gap:8px;padding:16px 0;min-height:48px;cursor:pointer;color:var(--link,#245f47);font-weight:650}
.biaya-surface .biaya-history>div{padding:0 0 18px}
.biaya-surface .biaya-history :is(p,li){font-size:14px}
.biaya-surface .biaya-history li{margin:10px 0}
.biaya-surface .biaya-history :is(h2,h3){font-size:15px;margin:16px 0 10px}
.biaya-surface .biaya-empty{padding:28px 12px;text-align:center;color:var(--muted,#53665b)}
.biaya-surface .biaya-payment-context{padding:18px;border:1px solid var(--line,#d4dfd7);border-radius:11px;background:var(--soft,#edf3ee);margin:0 0 22px}
.biaya-surface .biaya-payment-context :is(p,dl){margin:8px 0}
.biaya-surface .biaya-payment-context strong{font-variant-numeric:tabular-nums}
.biaya-editor input[type=checkbox]{display:inline-block;flex:none;width:20px;min-width:20px;max-width:20px;height:20px;min-height:20px;padding:0;margin:1px 0 0;vertical-align:middle;accent-color:var(--primary,#1d5947)!important}
.biaya-editor label:has(input[type=checkbox]){display:flex;align-items:flex-start;gap:10px;min-height:44px;line-height:1.5;padding:10px 0;margin:0;min-width:0}
.biaya-editor .biaya-item{border:1px solid var(--line,#d4dfd7);border-radius:12px;background:var(--surface,#fff);padding:16px 18px 18px;margin:14px 0}
.biaya-editor .biaya-item legend{color:var(--ink,#1b3027);font-size:14px;padding:0 5px}
.biaya-editor .biaya-item :is(input,select){font-size:14px}
.biaya-editor .biaya-item .biaya-item-main{display:grid;grid-template-columns:minmax(150px,1fr) minmax(180px,1.4fr) minmax(130px,.8fr);gap:12px}
.biaya-editor .biaya-item .biaya-item-meta{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 16px;margin-top:8px;padding-top:6px;border-top:1px solid var(--line,#d4dfd7)}
.biaya-editor .biaya-item-actions{justify-content:flex-end;gap:8px;margin-top:12px}
.biaya-editor .biaya-item-actions button{background:var(--soft,#edf3ee);color:var(--link,#245f47);border:1px solid var(--line,#d4dfd7);font-size:13px}
.biaya-editor .biaya-item-actions .biaya-item-delete{background:var(--biaya-danger-bg)!important;color:var(--biaya-danger)!important;border-color:currentColor!important}
.biaya-editor .biaya-default{background:var(--soft,#edf3ee);border:1px solid var(--line,#d4dfd7);margin:0 0 18px;padding:14px 16px}
.biaya-editor .biaya-default p{font-size:13px;color:var(--muted,#53665b);margin:5px 0 0}
.biaya-editor .biaya-default label{margin:0;color:var(--ink,#1b3027)}
.biaya-editor .biaya-fixed-field{padding:10px 12px;background:var(--soft,#edf3ee);border-radius:8px;color:var(--muted,#53665b);font-size:13px;line-height:1.5}
.biaya-editor .biaya-summary{background:var(--surface,#fff);border-color:var(--line,#d4dfd7)}
.biaya-editor .biaya-summary :is(dt,p){color:var(--muted,#53665b)}
.biaya-editor .biaya-summary dd{color:var(--ink,#1b3027)}
.biaya-editor .biaya-summary [data-save-direct]{background:var(--primary,#1d5947);color:var(--on-primary,#fff)}
.biaya-editor .biaya-summary :is(.secondary,.cancel){background:var(--surface,#fff);color:var(--link,#245f47);border-color:var(--line,#d4dfd7)}
.biaya-editor .biaya-contact-search>summary{font-size:14px;color:var(--link,#245f47)}
.expense-review .review-totals>div{background:var(--soft,#edf3ee);border:1px solid var(--line,#d4dfd7)}
.expense-review .review-totals dt,.expense-review .review-item dt{color:var(--muted,#53665b)}
.expense-review .review-totals dd,.expense-review .review-item dd{color:var(--ink,#1b3027)}
.expense-review .review-item{background:var(--surface,#fff);border-color:var(--line,#d4dfd7)}
html[data-theme=dark] main .biaya-surface .biaya-action{background:var(--primary)!important;color:var(--on-primary)!important;border-color:var(--primary)!important}
html[data-theme=dark] main .biaya-surface :is(.biaya-secondary,.biaya-toolbar>summary){background:var(--surface)!important;color:var(--link)!important;border-color:var(--line)!important}
html[data-theme=dark] main .biaya-surface .biaya-danger{background:var(--biaya-danger-bg)!important;color:var(--biaya-danger)!important;border-color:currentColor!important}
html[data-theme=dark] main .expense-review .review-totals>div{background:var(--soft)!important;color:var(--ink)!important;border-color:var(--line)!important}
html[data-theme=dark] main .expense-review :is(.review-totals dt,.review-item dt){color:var(--muted)!important}
html[data-theme=dark] main .expense-review :is(.review-totals dd,.review-item dd){color:var(--ink)!important}
html[data-theme=dark] main .biaya-surface .biaya-status--success{background:var(--biaya-success-bg)!important;color:var(--biaya-success)!important}
html[data-theme=dark] main .biaya-surface .biaya-status--warning{background:var(--biaya-warning-bg)!important;color:var(--biaya-warning)!important}
html[data-theme=dark] main .biaya-surface .biaya-status--danger{background:var(--biaya-danger-bg)!important;color:var(--biaya-danger)!important}
html[data-theme=dark] main .biaya-surface .biaya-status--info{background:var(--biaya-info-bg)!important;color:var(--biaya-info)!important}
:is(.biaya-surface,.biaya-editor,.expense-review) :focus-visible,.biaya-module-nav :focus-visible{outline:3px solid var(--focus,#28754e);outline-offset:3px}
@media(max-width:1100px){.biaya-editor .biaya-layout{grid-template-columns:minmax(0,1fr)}.biaya-editor .biaya-summary{position:static}.biaya-editor .biaya-item .biaya-item-main{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:760px){.biaya-surface .biaya-page-header{gap:14px;margin-bottom:16px}.biaya-surface .biaya-page-header h2{font-size:22px}.biaya-surface .biaya-toolbar{width:100%}.biaya-surface .biaya-metrics{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin:16px 0 20px}.biaya-surface .biaya-metric:first-child{grid-column:1/-1}.biaya-surface .biaya-metric{padding:13px 14px}.biaya-surface .biaya-metric dd{font-size:20px}.biaya-surface .biaya-filters{gap:10px}.biaya-surface .biaya-filters>label,.biaya-surface .biaya-filters>label:first-child{min-width:0;flex-basis:100%}.biaya-surface .biaya-filters button{width:100%}.biaya-surface .biaya-card{padding:14px}.biaya-editor .biaya-item{padding:12px 10px}.biaya-editor .biaya-item .biaya-item-main,.biaya-editor .biaya-item .biaya-item-meta{grid-template-columns:minmax(0,1fr)}.biaya-editor .biaya-item-actions{justify-content:flex-start}.biaya-module-nav{gap:4px;margin-bottom:18px}.biaya-module-nav a{padding:10px 12px;font-size:13px}}

.biaya-surface .biaya-filter-actions{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.biaya-surface .biaya-filter-actions :is(button,a){display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:10px 13px;border-radius:9px;text-decoration:none;line-height:1.4}
.biaya-surface :is(.biaya-filter-more,.biaya-filter-advanced){flex-basis:100%;min-width:0;margin:0;padding-top:8px;border-top:1px solid var(--line,#d4dfd7)}
.biaya-surface :is(.biaya-filter-more,.biaya-filter-advanced)>summary{display:flex;align-items:center;gap:8px;cursor:pointer;min-height:44px;color:var(--link,#245f47);font-size:14px;font-weight:650}
.biaya-surface :is(.biaya-filter-grid,.biaya-filter-extra){display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px 16px;min-width:0;margin-top:8px}
.biaya-surface :is(.biaya-filter-grid,.biaya-filter-extra)>label{min-width:0;margin:0;font-size:13px}
.biaya-surface .biaya-filter-count{display:inline-flex;align-items:center;justify-content:center;min-width:24px;min-height:24px;padding:2px 7px;border-radius:999px;background:var(--soft,#edf3ee);color:var(--ink,#1b3027);font-size:12px}
@media(max-width:760px){
 .biaya-surface table.biaya-responsive-table{display:block;min-width:0!important;width:100%;max-width:100%;border:0}
 .biaya-surface table.biaya-responsive-table thead{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);clip-path:inset(50%);white-space:nowrap;border:0}
 .biaya-surface table.biaya-responsive-table tbody{display:grid;grid-template-columns:minmax(0,1fr);gap:12px;width:100%;min-width:0}
 .biaya-surface table.biaya-responsive-table tbody tr{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 10px;border:1px solid var(--line,#d4dfd7);border-radius:11px;padding:8px;min-width:0;background:var(--surface,#fff)}
 .biaya-surface table.biaya-responsive-table tbody td{display:block;padding:8px 5px;border:0;min-width:0;text-align:left;font-size:14px;white-space:normal;overflow-wrap:anywhere}
 .biaya-surface table.biaya-responsive-table tbody td[data-label]::before{content:attr(data-label);display:block;margin:0 0 4px;color:var(--muted,#53665b);font-size:12px;line-height:1.4;font-weight:600}
 .biaya-surface table.biaya-responsive-table tbody td:first-child,.biaya-surface table.biaya-responsive-table tbody td:last-child,.biaya-surface table.biaya-responsive-table tbody td[colspan]{grid-column:1/-1}
 .biaya-surface table.biaya-responsive-table tbody td.biaya-money{display:flex;align-items:flex-start;justify-content:space-between;gap:12px;grid-column:1/-1;white-space:nowrap;font-variant-numeric:tabular-nums;overflow-wrap:normal}
 .biaya-surface table.biaya-responsive-table tbody td.biaya-money::before{flex:none;white-space:normal;text-align:left}
 .biaya-surface table.biaya-responsive-table tbody td .biaya-cell-note,.biaya-surface table.biaya-responsive-table tbody td small{display:block;margin-top:5px;font-size:12px;color:var(--muted,#53665b)}
 .biaya-surface :is(.biaya-filter-grid,.biaya-filter-extra){grid-template-columns:minmax(0,1fr);gap:10px}
 .biaya-surface .biaya-filter-actions{width:100%}.biaya-surface .biaya-filter-actions :is(a,button){flex:1;width:auto}
}
@media(prefers-reduced-motion:reduce){.biaya-surface *,.biaya-editor *,.expense-review *{scroll-behavior:auto}}
</style>'''
