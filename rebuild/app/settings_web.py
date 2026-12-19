"""Read-only settings document using the existing authenticated company shell."""
from fastapi import APIRouter,HTTPException,Request
from . import web,frontend_assets
router=APIRouter()
BASE='/pengaturan'
@router.get(BASE)
def settings(request:Request):
    active=web._session(request)
    if request.query_params:raise HTTPException(422,'Halaman ini tidak menerima parameter.')
    content='<div id="settings-empty"><section class="panel" aria-label="Pengaturan"><p class="empty" role="status" data-settings-fallback>Belum ada pengaturan yang tersedia.</p></section></div>'+frontend_assets.settings_markup()
    response=web._page('Pengaturan',content,active)
    if web._session(request)!=active:raise HTTPException(409,'Perusahaan atau sesi berubah. Buka kembali Pengaturan.')
    return response
