"""Authenticated React conversion shell; legacy record URLs remain valid."""
import os
import psycopg
from psycopg.types.json import Jsonb
from fastapi.responses import RedirectResponse
from html import escape
from uuid import UUID
from fastapi import APIRouter,Request,HTTPException
from . import web,frontend_assets
from .persediaan_forms import check_response_context
router=APIRouter();BASE='/manufaktur/konversi'
def shell(request):
    if os.getenv('LAJUR_PHYSICAL_LOTS72_ENABLED')!='1':raise HTTPException(404,'Tidak tersedia.')
    active=web._session(request)
    if active[1]is None:raise HTTPException(403,'Pilih perusahaan terlebih dahulu.')
    assets=frontend_assets.lot_conversion_markup()
    if not assets:raise HTTPException(503,'Konversi per lot belum tersedia. Tidak ada perubahan disimpan.')
    body='<div id="lajur-lot-conversion" data-company-id="'+escape(str(active[1]),quote=True)+'"><h1>Konversi Produk</h1><p role="status">Memuat konversi dan pilihan bahan…</p></div><noscript><p>Pemilihan lot membutuhkan JavaScript. Tidak ada transaksi disimpan.</p><p><a href="'+BASE+'?native=1">Buka riwayat dan formulir standar tanpa JavaScript</a>. Formulir standar memakai alokasi fisik otomatis; pilihan batch manual tersedia setelah JavaScript aktif.</p></noscript>'+assets
    response=web._page('Konversi Produk',body,active,frontend_header=True);response.headers['Cache-Control']='no-store';return response
@router.get(BASE)
def listing(request:Request,page:int=1,status:str='tercatat',native:str=''):
    if native=='1':
        from .konversi_web import listing as legacy
        return legacy(request,page,status)
    return shell(request)
@router.get(BASE+'/baru')
def new(request:Request,produk:str='',company:str='',q:str='',page:int=1,native:str=''):
    if native=='1':
        from .konversi_web import new as legacy
        return legacy(request,produk,company,q,page)
    return shell(request)
@router.get(BASE+'/dokumen/{ident}')
@router.get(BASE+'/dokumen/{ident}/ubah')
@router.get(BASE+'/dokumen/{ident}/hapus')
def document(request:Request,ident:UUID):return shell(request)


def _legacy_action(request,source,kind):
    active=web._session(request)
    if active[1]is None:raise HTTPException(403,'Pilih perusahaan terlebih dahulu.')
    query=dict(company_id=str(active[1]),id=str(source),warehouse_id=None,product_id=None,document_revision=None,q='',page=1,per_page=20)
    try:
        with web._principal(active,read_snapshot=True)as conn:
            row=conn.execute("SELECT lajur.baca_konversi_lot72('canonical_owner',%s::jsonb)",(Jsonb(query),)).fetchone()
            owner=row[0]if row else None
        check_response_context(request,active)
    except psycopg.Error:
        raise HTTPException(503,'Dokumen konversi belum dapat diperiksa. Tidak ada perubahan disimpan.')from None
    if owner is not None:
        try:root=UUID(owner['document_id'])
        except(ValueError,KeyError,TypeError):raise HTTPException(503,'Tautan dokumen konversi belum dapat diperiksa.')from None
        return RedirectResponse(BASE+'/dokumen/'+str(root)+'/'+kind,status_code=303)
    from . import konversi_koreksi_web as legacy
    return legacy.edit(request,source)if kind=='ubah'else legacy.delete(request,source)
@router.get(BASE+'/{source}/ubah')
def legacy_edit(request:Request,source:UUID):return _legacy_action(request,source,'ubah')
@router.get(BASE+'/{source}/hapus')
def legacy_delete(request:Request,source:UUID):return _legacy_action(request,source,'hapus')
