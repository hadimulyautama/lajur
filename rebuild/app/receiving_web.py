"""Thin authenticated React shell; business data travels through versioned API."""
import os,re
from fastapi import APIRouter,HTTPException,Request
from . import web,frontend_assets,pembelian_navigasi67
router=APIRouter()
BASE='/pembelian/penerimaan'
ID='[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'

@router.get(BASE)
@router.get(BASE+'/{rest:path}')
def page(request:Request,rest:str=''):
    if os.getenv('LAJUR_RECEIVING_ENABLED')!='1':raise HTTPException(404,'Tidak tersedia.')
    if not re.fullmatch('(?:|orders|new/'+ID+'|'+ID+'(?:/edit)?)',rest):raise HTTPException(404,'Halaman tidak ditemukan.')
    active=web._session(request)
    if active[1]is None:raise HTTPException(403,'Pilih perusahaan terlebih dahulu.')
    assets=frontend_assets.receiving_markup()
    if not assets:raise HTTPException(503,'Halaman Penerimaan belum tersedia. Tidak ada perubahan disimpan.')
    body=pembelian_navigasi67.shell('penerimaan')+'<div id="lajur-receiving" data-settlements="'+('1'if os.getenv('LAJUR_PURCHASING69_ENABLED')=='1'else'0')+'">'+frontend_assets.loading_status()+'</div><noscript><p>Penerimaan Barang membutuhkan JavaScript. Tidak ada transaksi disimpan. Aktifkan JavaScript untuk melanjutkan.</p></noscript>'+assets
    response=web._page('Pembelian',body,active,frontend_header=True)
    response.headers['Cache-Control']='no-store'
    return response
