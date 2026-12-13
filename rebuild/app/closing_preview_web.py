"""Read-only shell and staff ingress; Rust owns preview business rules."""
import os
from fastapi import APIRouter,HTTPException,Request
from starlette.concurrency import run_in_threadpool
from . import web,frontend_assets,receiving_api,header_navigasi,period_control_startup as gate
router=APIRouter()
BASE='/tutup-buku/pratinjau'
API='/api/v1/accounting/closing-preview'
@router.get(BASE)
def page(request:Request):
    if os.getenv('LAJUR_CLOSING_PREVIEW_ENABLED')!='1':raise HTTPException(404,'Tidak tersedia.')
    if not gate.compiled_contract():raise HTTPException(503,'Kontrak pratinjau belum siap. Buku tidak berubah.')
    active=web._session(request)
    if active[1]is None:raise HTTPException(403,'Pilih perusahaan terlebih dahulu.')
    # Reuse current role/session checks; there is no viewer or permission expansion.
    receiving_api.resolve(request,active)
    assets=frontend_assets.closing_preview_markup()
    if not assets:raise HTTPException(503,'Pratinjau belum tersedia. Buku tidak berubah.')
    response=web._page('Pratinjau Tutup Buku','<div id="lajur-closing-preview"></div><noscript><p>Aktifkan JavaScript untuk membaca pratinjau. Tidak ada perubahan buku.</p></noscript>'+header_navigasi.SCRIPT+assets,active,frontend_header=True)
    response.headers['Cache-Control']='no-store';return response
@router.get(API+'/bootstrap')
async def bootstrap(request:Request):
    if not gate.compiled_contract():return receiving_api.error('unavailable','Kontrak pratinjau belum siap.',503)
    return await run_in_threadpool(receiving_api._bootstrap,request,receiving_api.CLOSING_PREVIEW)
@router.get(API+'/snapshot')
async def snapshot(request:Request):
    if not gate.compiled_contract():return receiving_api.error('unavailable','Kontrak pratinjau belum siap.',503)
    return await receiving_api.proxy(request,'/snapshot',receiving_api.CLOSING_PREVIEW)
