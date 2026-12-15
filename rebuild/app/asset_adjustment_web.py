"""Thin canonical asset ingress: existing staff auth/CSRF and one Rust hop.
No asset, payment, journal or depreciation business writer lives here.
"""
from html import escape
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
@router.post(PREFIX+'/preview')
async def preview(request:Request):return await dispatch(request,'/preview')
@router.post(PREFIX+'/commands')
async def command(request:Request):return await dispatch(request,'/commands')

@router.get('/aset-tetap/{asset_id}/penyesuaian')
def page(request:Request,asset_id:UUID):
    if os.getenv(PROFILE.enabled_env)!='1':raise HTTPException(404,'Tidak tersedia.')
    if not gate.compiled_contract():raise HTTPException(503,'Penyesuaian belum siap. Aset tidak berubah.')
    active=web._session(request)
    # Same genuine human principal and membership as the private API, before
    # publishing an asset/acquisition identifier. No elevated or raw role switch.
    api.resolve(request,active)
    from . import aset_register as register,next110_startup
    with web._principal(active,read_snapshot=True)as conn:
        if not next110_startup.ready(conn):raise HTTPException(503,'Kontrak aset belum siap. Aset tidak berubah.')
        item=register.get(conn,asset_id)
        if not item:raise HTTPException(404,'Aset tidak ditemukan.')
        row=conn.execute('SELECT id FROM lajur.perolehan_nonstok_kandidat WHERE aset_id=%s',(asset_id,)).fetchone()
        if row is None:raise HTTPException(409,'Aset belum memiliki pengakuan yang dapat disesuaikan.')
        acquisition=row[0]
    assets=frontend_assets.asset_adjustment_markup()
    if not assets:raise HTTPException(503,'Formulir penyesuaian belum tersedia. Aset tidak berubah.')
    body='<p><a href="/aset-tetap/'+str(asset_id)+'">Kembali ke '+escape(item['nama'])+'</a></p><div id="lajur-asset-adjustment-app" data-company-id="'+str(active[1])+'" data-acquisition-id="'+str(acquisition)+'"></div><noscript><p>Aktifkan JavaScript untuk meninjau dampak. Aset tidak berubah.</p></noscript>'
    response=web._page('Penyesuaian Aset',body+assets,active,frontend_header=True)
    response.headers['Cache-Control']='no-store';return response
