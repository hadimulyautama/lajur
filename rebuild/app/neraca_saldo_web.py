"""Read-only company trial balance. No writer, cache, or new database privilege."""
from datetime import datetime
from html import escape
from uuid import UUID
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
import csv
import io
import re
import hashlib

from . import neraca_saldo as domain, web, isian_tanggal
from .kas_bank import rupiah
from .tampilan_tanggal import tanggal_tampil

router = APIRouter()
BASE = '/laporan/neraca-saldo'
STYLE = """<style>
.ns-filter .ns-zero{display:flex;gap:10px;align-items:center;min-height:44px;margin:18px 0}
.ns-filter .ns-zero input{width:20px;min-height:20px;flex:none;margin:2px 0 0}
.ns-filter .ns-zero span{font-size:14px;font-weight:500}
.ns-error,.ns-filter .lr-error{color:var(--alert,#9a2424);font-size:13px;margin:6px 0}
.ns-result table{min-width:960px}
.ns-result tbody th[scope=row],.ns-result thead th[rowspan]:first-child{position:sticky;left:0;z-index:1;background:var(--surface,#fff);box-shadow:1px 0 var(--line,#d8e3da)}
.ns-result thead th[rowspan]:first-child{background:var(--soft,#f1f6ef);z-index:2}
.ns-filter .form-grid{align-items:end}
@media(max-width:760px){.ns-filter .form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}}
.ns-result td.ns-money,.ns-result tfoot td{white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}
.ns-result th.ns-side{text-align:right}
.ns-result th[scope=colgroup]{text-align:center}
.ns-result .ns-group{border-left:1px solid var(--line,#d8e3da)}
.ns-result .ns-closing{background:var(--soft,#f1f6ef);font-weight:650}
.ns-result th[scope=row]{font-size:14px;font-weight:600;overflow-wrap:anywhere;max-width:160px}
.ns-result td.ns-name{min-width:160px;max-width:250px;overflow-wrap:anywhere}
.ns-result tfoot th,.ns-result tfoot td{border-top:2px solid #8ca393;font-weight:750}
.ns-result caption{text-align:left;color:var(--muted,#53665b);font-size:13px;padding:0 0 14px}
.ns-result .table-wrap:focus-visible{outline:3px solid #28754e;outline-offset:3px}
.ns-note{font-size:13px;color:var(--muted,#53665b)}
@media(max-width:760px){
.ns-result .table-wrap{overflow:visible}.ns-result table{display:block;min-width:0}.ns-result thead{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.ns-result caption{display:block;width:100%}.ns-result tbody,.ns-result tfoot{display:block}.ns-result tbody tr{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));border:1px solid var(--line,#d8e3da);border-radius:10px;margin:0 0 14px;overflow:hidden}
.ns-result tbody th[scope=row]{position:static;box-shadow:none;grid-column:1/-1;max-width:none;border:0;padding-bottom:0}
.ns-result td.ns-name{grid-column:1/-1;max-width:none;min-width:0}.ns-result td.ns-money{white-space:normal;overflow-wrap:anywhere;font-size:13px}
.ns-result td[data-label]:before{content:attr(data-label);display:block;font-size:11px;color:var(--muted,#53665b);font-weight:500}
.ns-result tfoot tr{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}.ns-result tfoot th{grid-column:1/-1}.ns-result tfoot td{white-space:normal;overflow-wrap:anywhere;font-size:13px}
}
@media(max-width:480px){.ns-filter .form-grid{grid-template-columns:minmax(0,1fr)}}
</style>"""


def filters(values, session, errors=None, per_page=20):
    errors = errors or {}
    first_error = next((key for key in ('awal','akhir') if key in errors), None)
    def field(key, label):
        return isian_tanggal.field(key,label,values.get(key,''),prefix='ns',help_id='ns-date-help',error=errors.get(key),autofocus=key==first_error)
    alert = '<p class="ns-error" role="alert">'+escape(errors.get('form','Periksa tanggal laporan yang ditandai di bawah.'))+'</p>' if errors else ''
    return (STYLE+isian_tanggal.STYLE+'<section class="panel ns-filter" aria-label="Filter Neraca Saldo">'+alert
        +f'<form method="get" action="{BASE}">'+web._company_hidden(session)+f'<input type="hidden" name="per_page" value="{per_page}">'
        +'<div class="form-grid">'+field('awal','Tanggal awal')+field('akhir','Tanggal akhir')+'</div>'
        +'<p class="ns-note" id="ns-date-help">Format DD-MM-YYYY. Tanggal awal dan akhir ikut dihitung.</p>'
        +'<label class="ns-zero"><input type="checkbox" name="nol" value="1"'
        +(' checked' if values.get('nol') == '1' else '')+'><span>Sertakan akun aktif tanpa saldo awal dan tanpa mutasi</span></label>'
        +'<button type="submit">Tampilkan</button></form></section>'+isian_tanggal.SCRIPT+RESTORE_SCRIPT)


RESTORE_SCRIPT = """<script>(()=>{
 const restore=()=>{const result=document.querySelector('main > .ns-result');if(!result)return;const footer=result.querySelector('[data-list-paging]');if(!footer)return;const select=footer.querySelector('select[name=per_page]');if(select)select.value=footer.dataset.listSize;update();};
 function update(){const result=document.querySelector('main > .ns-result');if(!result)return;const footer=result.querySelector('[data-list-paging]');if(!footer||footer.dataset.listCount==='')return;const status=footer.querySelector('[role=status]'),count=Number(footer.dataset.listCount),size=Number(footer.dataset.listSize),page=Number(footer.dataset.listPage),loaded=result.querySelectorAll('tbody tr').length;
 if(status.textContent.includes('belum dapat')||status.textContent.includes('berubah'))return;
 status.textContent=count===0?'0 data · Halaman 1 dari 1':matchMedia('(max-width:760px)').matches?loaded+' dari '+count+' akun ditampilkan': 'Menampilkan '+((page-1)*size+1)+'–'+Math.min(page*size,count)+' dari '+count+' akun · Halaman '+page+' dari '+Math.max(1,Math.ceil(count/size));}
 addEventListener('DOMContentLoaded',restore);addEventListener('load',restore);addEventListener('pageshow',restore);matchMedia('(max-width:760px)').addEventListener('change',()=>queueMicrotask(update));document.addEventListener('lajur:tables-updated',update);restore();
})();</script>"""


def preference_cookie(session):
    scope=f'{session[0]}:{session[1]}:neraca-saldo'.encode()
    return 'lajur_ns_size_'+hashlib.sha256(scope).hexdigest()[:24]


def paging(report, query, per_page):
    e=lambda x:escape(str(x),quote=True)
    page=getattr(report,'page',int(query.get('page',1)))
    count=getattr(report,'count',None)
    base={k:v for k,v in query.items() if k not in ('page','per_page')}
    opts=''.join(f'<option value="{n}"'+(' selected' if n==per_page else '')+f'>{n}</option>' for n in (10,20,50,100))
    hidden=''.join(f'<input type="hidden" name="{e(k)}" value="{e(v)}">' for k,v in base.items())
    total_pages=max(1,(count+per_page-1)//per_page) if count is not None else 1
    if count is None:status='Memuat jumlah akun…'
    elif count==0:status='0 data · Halaman 1 dari 1'
    else:status=f'Menampilkan {(page-1)*per_page+1}–{min(page*per_page,count)} dari {count} akun · Halaman {page} dari {total_pages}'
    links=''
    for target,label,ok in ((page-1,'Sebelumnya',page>1),(page+1,'Berikutnya',page<total_pages)):
        links+=f'<a href="{e(BASE+"?"+urlencode(dict(base,per_page=per_page,page=target)))}">{label}</a>' if ok and count is not None else f'<span aria-disabled="true">{label}</span>'
    download='<a href="'+e(BASE+'.csv?'+urlencode(base))+'">Unduh CSV seluruh akun</a>' if count is not None else ''
    return (f'<div class="list-paging" data-list-paging data-list-key="page" data-list-count="{count if count is not None else ""}" data-list-page="{page}" data-list-size="{per_page}" data-list-path="{BASE}">'
        +f'<form method="get" action="{BASE}">'+hidden+'<input type="hidden" name="page" value="1"><label>Jumlah data per halaman<select name="per_page" aria-label="Jumlah data per halaman">'+opts+'</select></label><button type="submit">Tampilkan</button></form>'
        +'<span role="status">'+status+'</span><nav aria-label="Halaman akun">'+links+'</nav></div>'+download)


def table(selected, report=None, *, query=None, per_page=20):
    label = 'Menampilkan '+tanggal_tampil(selected.start)+' s.d. '+tanggal_tampil(selected.end)
    groups = [('opening','Saldo awal'),('movement','Mutasi'),('closing','Saldo akhir')]
    head = '<tr><th scope="col" rowspan="2" id="ns-code">Kode</th><th scope="col" rowspan="2" id="ns-name">Nama akun</th>'
    head += ''.join(f'<th scope="colgroup" colspan="2" id="ns-{key}" class="ns-group">{title}</th>' for key,title in groups)+'</tr><tr>'
    for key,_ in groups:
        head += ''.join(f'<th scope="col" id="ns-{key}-{side}" class="ns-side{" ns-group" if side=="d" else ""}">{title}</th>' for side,title in [('d','Debit'),('k','Kredit')])
    head += '</tr>'
    body = footer = empty = ''
    if report is not None:
        for n,row in enumerate(report.rows):
            name = escape(row.name)+(' <span class="ns-note">(nonaktif)</span>' if not row.active else '')
            body += f'<tr><th scope="row" id="ns-row-{getattr(report,"page",1)}-{n}">{escape(row.code)}</th><td class="ns-name">{name}</td>'
            for i,amount in enumerate(row.columns):
                group = groups[i//2][0];side = 'd' if i%2==0 else 'k'
                classes='ns-money'+(' ns-group' if i%2==0 else '')+(' ns-closing' if i>=4 else '')
                body += f'<td data-label="{groups[i//2][1]} {"Debit" if side=="d" else "Kredit"}" class="{classes}" headers="ns-row-{getattr(report,"page",1)}-{n} ns-{group} ns-{group}-{side}">{rupiah(amount)}</td>'
            body += '</tr>'
        if not report.rows:
            empty = '<p class="empty" role="status">Tidak ada saldo awal atau mutasi untuk rentang ini.</p>'
        footer = '<tfoot><tr><th scope="row" colspan="2" id="ns-total">Total seluruh akun</th>'
        for i,amount in enumerate(report.totals):
            group = groups[i//2][0];side = 'd' if i%2==0 else 'k'
            footer += f'<td data-label="{groups[i//2][1]} {"Debit" if side=="d" else "Kredit"}" headers="ns-total ns-{group} ns-{group}-{side}" class="ns-money{" ns-group" if i%2==0 else ""}{" ns-closing" if i>=4 else ""}">{rupiah(amount)}</td>'
        footer += '</tr></tfoot>'
    html = ('<section class="panel ns-result" aria-labelledby="ns-heading"><h2 id="ns-heading">Ringkasan per akun</h2>'
        +empty+'<div class="table-wrap" role="region" tabindex="0" aria-label="Tabel Neraca Saldo"><table>'
        +f'<caption>{escape(label)} · Semua nilai dalam rupiah (Rp).</caption><thead>'+head+'</thead><tbody>'+body+'</tbody>'+footer+'</table></div>'+paging(report, query or {}, per_page)
        +'<p class="ns-note">Saldo mengikuti jurnal terposting, termasuk pembalik. Akun induk menampilkan aktivitas langsung, bukan subtotal. '
        +'Akun bersaldo akhir nol tetap tampil bila memiliki saldo awal atau mutasi. Koreksi dilakukan melalui transaksi sumber.</p></section>')
    # The pending table stays in the DOM after streaming; keep IDs distinct.
    return html if report is not None else html.replace('id="ns-', 'id="ns-pending-').replace('aria-labelledby="ns-', 'aria-labelledby="ns-pending-')


@router.get(BASE)
def trial_balance(request: Request):
    if not web._posting_enabled():
        raise HTTPException(404, 'Tidak tersedia.')
    session = web._session(request)
    params = request.query_params
    raw = dict(params)
    errors = {}
    allowed = {'awal','akhir','nol','company','per_page','page'}
    if any(key not in allowed or len(params.getlist(key)) != 1 for key in params):
        errors['form'] = 'Filter tidak sah. Periksa tanggal dan tampilkan kembali.'
    page_raw=raw.pop('page','1')
    size_raw=raw.pop('per_page',getattr(request,'cookies',{}).get(preference_cookie(session),'20'))
    per_page=int(size_raw) if size_raw in ('10','20','50','100') else 20
    if not re.fullmatch(r'[1-9][0-9]{0,5}',page_raw) or int(page_raw)>100000:
        errors['form']='Halaman tidak sah. Tampilkan kembali dari halaman pertama.'
    page=int(page_raw) if not errors else 1
    company = raw.pop('company', None)
    if company is not None:
        try:
            if UUID(company) != session[1]:
                raise ValueError
        except (ValueError, TypeError, AttributeError):
            errors['form'] = 'Perusahaan sudah berubah. Periksa perusahaan aktif dan tampilkan kembali.'
    today = datetime.now(ZoneInfo('Asia/Jakarta')).date()
    try:
        selected = domain.period(raw, today)
    except domain.InvalidRange as error:
        errors.update(error.errors)
        selected = None
    if not raw:
        values = {'awal':today.replace(month=1,day=1).isoformat(),'akhir':today.isoformat()}
    else:
        values = {k: str(v)[:100] for k,v in raw.items() if k in ('awal','akhir','nol')}
    description = ('Rentang laporan: '+tanggal_tampil(selected.start)+' s.d. '+tanggal_tampil(selected.end)
                   +' · Semua nilai dalam rupiah (Rp).') if selected is not None and not errors else 'Periksa filter untuk menampilkan saldo awal, mutasi dan saldo akhir.'
    if not raw and not errors:description += ' · Rentang awal: 1 Januari tahun berjalan sampai hari ini; dapat diubah.'
    fixed = '<p class="subtitle" id="ns-period-summary">'+escape(description)+'</p>'+filters(values,session,errors,per_page)
    if errors:
        response = web._page('Neraca Saldo',fixed,session)
        response.status_code = 422
        return response
    def load():
        with web._principal(session, read_snapshot=True) as connection:
            report = domain.read_page(connection, selected, page, per_page)
        return table(selected, report, query=retry, per_page=per_page)
    retry={'awal':selected.start.isoformat(),'akhir':selected.end.isoformat(),'company':str(session[1])}
    if selected.zero:retry['nol']='1'
    retry.update(per_page=per_page,page=page)
    response=web._stream_page('Neraca Saldo',session,request,load,table(selected,query=retry,per_page=per_page),fixed=fixed,retry_query=urlencode(retry))
    if 'per_page' in params:
        response.set_cookie(preference_cookie(session),str(per_page),max_age=31536000,path=BASE,secure=True,httponly=True,samesite='lax')
    return response


@router.get(BASE+'.csv')
def trial_balance_csv(request: Request):
    if not web._posting_enabled():raise HTTPException(404,'Tidak tersedia.')
    session=web._session(request)
    params=request.query_params
    if any(k not in ('awal','akhir','nol','company') or len(params.getlist(k))!=1 for k in params):
        raise HTTPException(422,'Filter tidak sah.')
    values=dict(params)
    company=values.pop('company',None)
    if company is not None and company!=str(session[1]):raise HTTPException(422,'Perusahaan sudah berubah.')
    try:selected=domain.period(values,datetime.now(ZoneInfo('Asia/Jakarta')).date())
    except domain.InvalidRange:raise HTTPException(422,'Tanggal laporan tidak sah.')
    with web._principal(session,read_snapshot=True) as connection:
        report=domain.read(connection,selected)
    with web._principal(session):pass
    if web._session(request)[:2]!=session[:2]:raise HTTPException(403,'Perusahaan sudah berubah.')
    content=io.StringIO(newline='');writer=csv.writer(content)
    writer.writerow(('Kode','Nama akun','Saldo awal debit','Saldo awal kredit','Mutasi debit','Mutasi kredit','Saldo akhir debit','Saldo akhir kredit'))
    def cell(value):
        # Keep spreadsheet formula-like account labels inert.
        return "'"+value if (value.lstrip().startswith(('=','+','-','@')) or value.startswith(('\t','\r','\n'))) else value
    for row in report.rows:writer.writerow((cell(row.code),cell(row.name),*(f'{n//100}.{n%100:02d}' for n in row.columns)))
    writer.writerow(('Total seluruh akun','',*(f'{n//100}.{n%100:02d}' for n in report.totals)))
    return Response('\ufeff'+content.getvalue(),media_type='text/csv; charset=utf-8',headers={'Cache-Control':'no-store','Content-Disposition':'attachment; filename="neraca-saldo.csv"','X-Content-Type-Options':'nosniff'})
