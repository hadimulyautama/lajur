"""Thin canonical asset ingress: existing staff auth/CSRF and one Rust hop.
No asset, payment, journal or depreciation business writer lives here.
"""
import os
from uuid import UUID
from fastapi import APIRouter,HTTPException,Request
from starlette.concurrency import run_in_threadpool
from . import receiving_api as api,period_control_startup as gate,web,frontend_assets
router=APIRouter();PROFILE=api.ASSET_ADJUSTMENT;PREFIX=PROFILE.prefix

def held():return api.error('unavailable','Penyesuaian aset belum terhubung ke kontrak terverifikasi. Tidak ada perubahan.',503)

@router.get(PREFIX+'/bootstrap')
async def bootstrap(request:Request):
    if not gate.compiled_contract():return held()
    return await run_in_threadpool(api._bootstrap,request,PROFILE)

async def dispatch(request,suffix):
    if not gate.compiled_contract():return held()
    return await api.proxy(request,suffix,PROFILE)

@router.get(PREFIX+'/acquisitions/{acquisition_id}')
async def book(request:Request,acquisition_id:UUID):return await dispatch(request,'/acquisitions/'+str(acquisition_id))
@router.get(PREFIX+'/acquisitions/{acquisition_id}/options')
async def options(request:Request,acquisition_id:UUID):return await dispatch(request,'/acquisitions/'+str(acquisition_id)+'/options')
@router.get(PREFIX+'/acquisitions/{acquisition_id}/history')
async def history(request:Request,acquisition_id:UUID):return await dispatch(request,'/acquisitions/'+str(acquisition_id)+'/history')
@router.post(PREFIX+'/preview')
async def preview(request:Request):return await dispatch(request,'/preview')
@router.post(PREFIX+'/commands')
async def command(request:Request):return await dispatch(request,'/commands')

def history_panel(active,acquisition,asset_id):
    """Recorded adjustments on Detail Aset; the same bundle and API, reading only."""
    from . import frontend_assets as assets
    markup=assets.asset_adjustment_markup()
    if not markup:return ''
    return '<section class="panel"><div id="lajur-asset-adjustment-app" data-view="history" data-company-id="'+str(active[1])+'" data-acquisition-id="'+str(acquisition)+'" data-asset-id="'+str(asset_id)+'"></div></section>'+markup

@router.get('/aset-tetap/{asset_id}/penyesuaian')
def page(request:Request,asset_id:UUID):
    if os.getenv(PROFILE.enabled_env)!='1':raise HTTPException(404,'Tidak tersedia.')
    if not gate.compiled_contract():raise HTTPException(503,'Penyesuaian belum siap. Aset tidak berubah.')
    active=web._session(request)
    # Same genuine human principal and membership as the private API, before
    # publishing an asset/acquisition identifier. No elevated or raw role switch.
    api.resolve(request,active)
    from . import aset_register as register,aset_register_web as register_web,next110_startup,aset_ui_web as ui
    with web._principal(active,read_snapshot=True)as conn:
        if not next110_startup.ready(conn):raise HTTPException(503,'Kontrak aset belum siap. Aset tidak berubah.')
        item=register.get(conn,asset_id)
        if not item:raise HTTPException(404,'Aset tidak ditemukan.')
        row=conn.execute('SELECT id FROM lajur.perolehan_nonstok_kandidat WHERE aset_id=%s',(asset_id,)).fetchone()
        acquisition=row[0]if row else None
    context=ui.STYLE+ui.asset_identity(item['nomor'],item['nama'])
    if acquisition is None:
        response=web._page('Penyesuaian Aset',context+'<section class="panel" role="alert"><h2>Penyesuaian belum tersedia</h2><p>Aset ini belum memiliki pengakuan dari Pembelian. Penyesuaian memerlukan satu pengakuan aset aktif.</p></section>',active)
        response.status_code=409;response.headers['Cache-Control']='no-store';return response
    assets=frontend_assets.asset_adjustment_markup()
    if not assets:raise HTTPException(503,'Formulir penyesuaian belum tersedia. Aset tidak berubah.')
    body=context+'<div id="lajur-asset-adjustment-app" data-company-id="'+str(active[1])+'" data-acquisition-id="'+str(acquisition)+'" data-asset-id="'+str(asset_id)+'" data-asset-editable="'+('1'if register_web.writable()else'0')+'"></div><noscript><p>Aktifkan JavaScript untuk meninjau dampak. Aset tidak berubah.</p></noscript>'
    response=web._page('Penyesuaian Aset',body+assets,active)
    response.headers['Cache-Control']='no-store';return response
