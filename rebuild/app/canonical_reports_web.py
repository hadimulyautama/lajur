"""Read-only application shell/ingress. Rust owns report contracts and rules."""
import os
from fastapi import APIRouter,HTTPException,Request
from starlette.concurrency import run_in_threadpool
from . import receiving_api as api,period_control_startup as gate,frontend_assets,web
router=APIRouter();PROFILE=api.CANONICAL_REPORTS;PREFIX=PROFILE.prefix

def available():return os.getenv(PROFILE.enabled_env)=='1'and gate.compiled_contract()
def held():return api.error('unavailable','Laporan belum terhubung ke kontrak terverifikasi.',503)
@router.get(PREFIX+'/bootstrap')
async def bootstrap(request:Request):
    if not gate.compiled_contract():return held()
    return await run_in_threadpool(api._bootstrap,request,PROFILE)
@router.get(PREFIX+'/snapshot')
async def snapshot(request:Request):
    if not gate.compiled_contract():return held()
    return await api.proxy(request,'/snapshot',PROFILE)

def shell(request,kind):
    if os.getenv(PROFILE.enabled_env)!='1':raise HTTPException(404,'Tidak tersedia.')
    if not gate.compiled_contract():raise HTTPException(503,'Kontrak laporan belum siap.')
    active=web._session(request);api.resolve(request,active)
    assets=frontend_assets.canonical_reports_markup()
    if not assets:raise HTTPException(503,'Tampilan laporan belum tersedia.')
    title='Neraca'if kind=='balance'else'Arus Kas'
    body='<div id="lajur-canonical-reports" data-company-id="'+str(active[1])+'" data-kind="'+kind+'"></div><noscript><p>Aktifkan JavaScript untuk membaca laporan. Tidak ada perubahan buku.</p></noscript>'
    response=web._page(title,body+assets,active,frontend_header=True);response.headers['Cache-Control']='no-store';return response
@router.get('/laporan/neraca')
def balance(request:Request):return shell(request,'balance')
@router.get('/laporan/arus-kas')
def cash(request:Request):return shell(request,'cash')
