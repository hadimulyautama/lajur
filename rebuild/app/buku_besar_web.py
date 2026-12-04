"""Ledger pages and progressive read-only panels under the existing tenant guards."""
from dataclasses import replace
from datetime import datetime
from zoneinfo import ZoneInfo
from uuid import UUID
import os
import psycopg
from fastapi import APIRouter,HTTPException,Request
from fastapi.responses import HTMLResponse
from . import buku_besar as domain,buku_besar_tampilan as view,web,jurnal_umum_gate
from .persediaan_forms import check_response_context,checked_json
router=APIRouter();BASE=view.BASE

def enabled():return os.environ.get('LAJUR_BUKU_BESAR_ENABLED')=='1'
def session(request):
    if not enabled() or not web._posting_enabled():raise HTTPException(404,'Tidak tersedia.')
    return web._session(request)
def available(conn):
    if not jurnal_umum_gate.ready(conn):raise HTTPException(503,'Buku Besar belum siap. Buka ulang halaman.')
def validate_company(active,values):
    company=values.get('company')
    if company is not None:
        try:match=UUID(company)==active[1]
        except (ValueError,TypeError,AttributeError):match=False
        if not match:raise domain.Invalid('Perusahaan telah berubah. Buka kembali Buku Besar.')
def raw_values(request,active,allowed):
    params=request.query_params
    if any(k not in allowed or len(params.getlist(k))!=1 for k in params):raise domain.Invalid('Filter tidak sah. Buka kembali Buku Besar.')
    values=dict(params);validate_company(active,values);return values

def render_values(selected,raw):
    if selected:return dict(awal=selected.period.start.isoformat(),akhir=selected.period.end.isoformat(),akun=selected.account,kosong='1' if selected.show_empty else '0',mode=selected.mode,per_page=str(selected.page_size),baris_per_page=str(selected.line_size))
    return {k:str(raw.get(k,''))[:100] for k in ('awal','akhir','akun','kosong','mode','per_page','baris_per_page')}

def ledger_report(request:Request):
    active=session(request);errors={};raw=dict(request.query_params);selected=None
    try:
        raw=raw_values(request,active,{'awal','akhir','company','mode','akun','kosong','halaman','rincian','baris','per_page','baris_per_page'})
        selected=domain.select(raw,datetime.now(ZoneInfo('Asia/Jakarta')).date())
    except (domain.Invalid,domain.InvalidRange) as exc:errors.update(exc.errors)
    values=render_values(selected,raw);fixed=view.filters(values,selected,active[1],errors)
    if errors:
        response=web._page('Buku Besar',fixed,active);response.status_code=422;return response
    def load():
        try:
            with web._principal(active,read_snapshot=True) as conn:
                available(conn);report=domain.read(conn,selected);choices=domain.choices(conn,selected.account)
                if selected.detail:
                    accounts=tuple(a for a in report.accounts if a.code==selected.detail)
                    if not accounts:raise domain.Invalid('Rincian akun tidak ada pada halaman ini. Gunakan filter akun.')
                elif selected.mode=='expanded' and selected.account:accounts=report.accounts
                else:accounts=()
                details=domain.details(conn,selected,accounts)
            return view.result(selected,active[1],report,details,choices)
        except domain.Invalid as exc:return view.error(str(exc))
    retry=view.query(selected,active[1]).split('?',1)[1]
    return web._stream_page('Buku Besar',active,request,load,view.result(selected,active[1]),fixed=fixed,retry_query=retry)

@router.get(BASE+'/rincian')
def detail_panel(request:Request):
    active=session(request)
    try:
        raw=raw_values(request,active,{'awal','akhir','company','akun','baris','filter_akun','mode','halaman','per_page','baris_per_page'})
        code=raw.get('akun','').strip()
        if not code:raise domain.Invalid('Pilih akun.','akun')
        selected=domain.select(dict(raw,akun=raw.get('filter_akun',''),rincian=code),datetime.now(ZoneInfo('Asia/Jakarta')).date())
        with web._principal(active,read_snapshot=True) as conn:
            available(conn);account=domain.account(conn,code,selected);value=domain.details(conn,selected,(account,))[code]
        check_response_context(request,active)
        body=view.detail(value,selected,active[1]);status=200
    except (domain.Invalid,domain.InvalidRange) as exc:body=view.error(str(exc));status=422
    except psycopg.Error:body=view.error('Rincian belum dapat dimuat. Coba lagi dengan filter yang sama.');status=503
    return HTMLResponse(body,status_code=status,headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'same-origin'})

@router.get(BASE+'/pilihan')
def account_choices(request:Request):
    active=session(request)
    try:
        raw=raw_values(request,active,{'company','q'});query=raw.get('q','')
        with web._principal(active,read_snapshot=True) as conn:
            available(conn);domain.budget(conn);rows=domain.choices(conn,query)
        data=dict(company=str(active[1]),items=[dict(value=c,label=c+' · '+n+(' (nonaktif)' if not active_flag else '')) for c,n,active_flag in rows])
        return checked_json(request,active,data)
    except domain.Invalid as exc:raise HTTPException(422,str(exc)) from None
