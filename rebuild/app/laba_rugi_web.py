"""Read-only canonical report using the released shell/principal guards."""
from .list_paging import size as list_size,window as list_window,history_controls,page as list_page
from datetime import datetime
from html import escape
from uuid import UUID
from urllib.parse import urlencode
from zoneinfo import ZoneInfo
from fastapi import APIRouter,HTTPException,Request
from . import laba_rugi as domain,web,isian_tanggal
from .kas_bank import rupiah
from .tampilan_tanggal import tanggal_tampil

router=APIRouter()
BASE='/laporan/laba-rugi'
STYLE="""<style>
.lr-filter .form-grid{align-items:end}.lr-filter .date-human{min-inline-size:0;max-inline-size:100%}
.lr-filter .lr-submit{display:flex;align-items:end;margin-top:18px;gap:14px;flex-wrap:wrap}
.lr-note{font-size:13px;color:#53665b}.lr-error{font-size:13px;color:#9a2424;margin:6px 0}
.lr-status{padding:12px 16px;background:#fff4d6;color:#704515;border:1px solid #e6d49b;border-radius:10px;margin:0 0 20px}
.lr-status strong{display:block;font-size:14px}.lr-status p{margin:4px 0 0;font-size:13px}
.lr-status details{margin-top:8px;font-size:13px}.lr-status summary{cursor:pointer;min-height:44px;padding-block:6px}
.lr-summary{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:0;padding:0;overflow:hidden}
.lr-summary>div{padding:20px 24px;min-width:0}.lr-summary>div+div{border-left:1px solid #e0e9e1}
.lr-summary dt{font-size:13px;color:#53665b}.lr-summary dd{margin:8px 0 0;font-size:clamp(18px,2vw,24px);font-weight:750;letter-spacing:-.025em;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
.lr-summary .lr-pending{color:#6b7b70;letter-spacing:3px}
.lr-table{width:100%}.lr-table .lr-money{white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}
.lr-table .lr-account{font-size:14px;font-weight:600;color:var(--ink,#213d31);overflow-wrap:anywhere;min-width:130px}
.lr-code{display:block;font-size:12px;color:#607167;font-weight:400;margin-top:2px;overflow-wrap:anywhere}
.lr-table tfoot th,.lr-table tfoot td{font-weight:750;border-top:2px solid #8ca393}
.lr-table caption{text-align:left;font-size:13px;color:#53665b;padding-bottom:10px}
.lr-detail .table-wrap:focus-visible,.lr-status summary:focus-visible{outline:3px solid #28754e;outline-offset:3px}
@media(max-width:760px){.lr-filter .form-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.lr-summary{display:block}.lr-summary>div{padding:12px 19px}.lr-summary>div+div{border-left:0;border-top:1px solid #e0e9e1}.lr-summary dd{font-size:22px;margin-top:4px}.lr-table th,.lr-table td{padding:12px 7px}.lr-filter .lr-submit button{width:100%}}
@media(max-width:480px){.lr-filter .form-grid{grid-template-columns:minmax(0,1fr)}}
</style>"""

def filters(values,session,errors=None):
    errors=errors or {};first=next((key for key in ('awal','akhir') if key in errors),None)
    def field(key,label):
        return isian_tanggal.field(key,label,values.get(key,''),prefix='lr',help_id='lr-date-help',error=errors.get(key),autofocus=key==first)
    alert='<p class="lr-error" role="alert">'+escape(errors.get('form','Periksa tanggal yang ditandai.'))+'</p>' if errors else ''
    return STYLE+isian_tanggal.STYLE+'<section class="panel lr-filter" aria-label="Filter Laba Rugi">'+alert+'<form method="get" action="'+BASE+'">'+web._company_hidden(session)+'<div class="form-grid">'+field('awal','Tanggal awal')+field('akhir','Tanggal akhir')+'</div><div class="lr-submit"><button type="submit">Tampilkan</button><span class="lr-note" id="lr-date-help">Format DD-MM-YYYY. Tanggal awal dan akhir ikut dihitung.</span></div></form></section>'+isian_tanggal.SCRIPT

def status():
    return '<aside class="lr-status" aria-label="Status verifikasi laporan"><strong>Belum diverifikasi terhadap penutupan</strong><p>Angka mencakup seluruh jurnal terposting pada rentang ini.</p><details><summary>Apa arti status ini?</summary><p>Jika terdapat jurnal penutup, nilainya masih ikut dihitung. Selisih jurnal belum menunjukkan laba sebelum penutupan yang terverifikasi. Koreksi dilakukan melalui transaksi sumber.</p></details></aside>'

def result(selected,report=None):
    label=tanggal_tampil(selected.start)+' s.d. '+tanggal_tampil(selected.end)
    values=[('Pendapatan dari jurnal',report.income if report is not None else None),('Beban dari jurnal',report.expense if report is not None else None),('Selisih jurnal',report.canonical_difference if report is not None else None)]
    summary='<dl class="panel lr-summary" aria-label="Ringkasan jurnal">'
    for name,value in values:summary+='<div><dt>'+name+'</dt><dd'+(' class="lr-pending"' if value is None else '')+'>'+('—' if value is None else rupiah(value))+'</dd></div>'
    summary+='</dl>'
    if report is None:return summary+'<section class="panel lr-detail" aria-label="Kerangka rincian"><h2>Rincian pendapatan dan beban</h2><p class="lr-note">Rincian akun akan tampil di sini.</p></section>'
    if not report.has_activity:return summary+'<section class="panel"><p class="empty" role="status">Tidak ada mutasi pendapatan atau beban pada rentang ini.</p></section>'
    from . import daftar_transaksi_mobile as mobile
    # Keep semantic row headers and the original totals; only the narrow-screen
    # record container changes. Generic paging already deduplicates stable keys.
    record_style='''<style>@media screen and (max-width:760px){
.lr-table[data-record-list] tr[data-record-row]>th{display:block;min-width:0;max-width:100%;padding:8px 0;border:0;text-align:left;white-space:normal;overflow-wrap:anywhere}
.lr-table[data-record-list] th[data-record-label]::before{content:attr(data-record-label);display:block;margin-bottom:4px;font-size:12px;font-weight:650;color:var(--muted,#53665b)}
.lr-table[data-record-list]>tfoot,.lr-table[data-record-list]>tfoot>tr{display:block}.lr-table[data-record-list]>tfoot>tr>:is(th,td){display:block;white-space:normal;text-align:left;max-width:100%}
}</style>'''
    body=mobile.STYLE+record_style+summary
    for category,title,total in [('pendapatan','Pendapatan',report.income),('beban','Beban',report.expense)]:
        rows=[row for row in report.rows if row.category==category];section_id='lr-'+category
        body+='<section class="panel lr-detail" aria-labelledby="'+section_id+'"><h2 id="'+section_id+'">'+title+'</h2>'
        if not rows:body+='<p class="empty">Tidak ada mutasi '+category+' pada rentang ini.</p>'
        else:
            body+='<div class="table-wrap" role="region" tabindex="0" aria-label="Rincian '+category+'"><table class="lr-table" data-record-list data-list-primary><caption>'+escape(label)+' · Nilai dalam rupiah (Rp).</caption><thead><tr><th scope="col">Akun</th><th scope="col" class="lr-money">Jumlah</th></tr></thead><tbody>'
            for row in list_window(rows,category+"_page")[:list_size()]:
                name=escape(row.name)+(' <span class="lr-note">(nonaktif)</span>' if not row.active else '')
                key='profit-loss:'+category+':'+row.code
                body+='<tr data-record-row data-row-key="'+escape(key,quote=True)+'"><th scope="row" class="lr-account" data-record-label="Akun">'+name+'<span class="lr-code">'+escape(row.code)+'</span></th><td class="lr-money" data-record-label="Jumlah">'+rupiah(row.amount)+'</td></tr>'
            body+='</tbody><tfoot><tr><th scope="row">Total '+category+'</th><td class="lr-money">'+rupiah(total)+'</td></tr></tfoot></table></div>'
        body+=history_controls(list_window(rows,category+'_page'),category+'_page',title+' per halaman')+'</section>'
    return body+'<p class="lr-note">Akun induk menampilkan aktivitas langsungnya, bukan subtotal anak. Akun nonaktif dan akun neto nol tetap disertakan bila memiliki mutasi. Semua pembalik mengikuti tanggal jurnalnya.</p>'

@router.get(BASE)
def profit_loss(request:Request):
    if not web._posting_enabled():raise HTTPException(404,'Tidak tersedia.')
    session=web._session(request);params=request.query_params;raw=dict(params);errors={}
    if any(key not in {'awal','akhir','company','per_page','pendapatan_page','beban_page'} or len(params.getlist(key))!=1 for key in params):errors['form']='Filter tidak sah. Periksa tanggal dan tampilkan kembali.'
    company=raw.pop('company',None)
    for key in ('per_page','pendapatan_page','beban_page'):
        raw.pop(key,None)
    try:list_page('pendapatan_page');list_page('beban_page')
    except ValueError:errors['form']='Halaman tidak valid.'
    if company is not None:
        try:
            if UUID(company)!=session[1]:raise ValueError
        except (ValueError,TypeError,AttributeError):errors['form']='Perusahaan sudah berubah. Periksa perusahaan aktif dan tampilkan kembali.'
    today=datetime.now(ZoneInfo('Asia/Jakarta')).date()
    try:selected=domain.period(raw,today)
    except domain.InvalidRange as error:errors.update(error.errors);selected=None
    values={'awal':selected.start.isoformat(),'akhir':selected.end.isoformat()} if selected is not None else {k:str(v)[:100] for k,v in raw.items() if k in ('awal','akhir')}
    description=('Rentang laporan: '+tanggal_tampil(selected.start)+' s.d. '+tanggal_tampil(selected.end)+' · Jurnal terposting.') if selected is not None and not errors else 'Pilih rentang tanggal untuk menampilkan rincian jurnal.'
    fixed='<p class="subtitle">'+escape(description)+'</p>'+filters(values,session,errors)+status()
    if errors:
        response=web._page('Laba Rugi',fixed,session);response.status_code=422;return response
    def load():
        with web._principal(session,read_snapshot=True) as connection:report=domain.read(connection,selected)
        return result(selected,report)
    retry_query=urlencode(dict(awal=selected.start.isoformat(),akhir=selected.end.isoformat(),company=str(session[1]),per_page=list_size(),pendapatan_page=list_page('pendapatan_page'),beban_page=list_page('beban_page')))
    return web._stream_page('Laba Rugi',session,request,load,result(selected),fixed=fixed,retry_query=retry_query)
