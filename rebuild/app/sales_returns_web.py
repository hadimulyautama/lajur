"""Authenticated Retur workspace, inside the existing Sales navigation."""
import os,re
from html import escape
from fastapi import APIRouter,HTTPException,Request
from . import web,frontend_assets,penjualan_navigasi
router=APIRouter();BASE='/penjualan/retur'
ID='[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
@router.get(BASE)
@router.get(BASE+'/{rest:path}')
def page(request:Request,rest:str=''):
    if os.getenv('LAJUR_SALES_RETURN74_ENABLED')!='1':raise HTTPException(404,'Tidak tersedia.')
    if not re.fullmatch('(?:|sumber|baru/'+ID+'|dokumen/'+ID+'(?:/(?:ubah|hapus|duplikat))?)',rest):raise HTTPException(404,'Halaman tidak ditemukan.')
    active=web._session(request)
    if active[1]is None:raise HTTPException(403,'Pilih perusahaan terlebih dahulu.')
    assets=frontend_assets.sales_returns_markup()
    if not assets:raise HTTPException(503,'Halaman Retur belum tersedia. Tidak ada perubahan disimpan.')
    body='<div class="page-heading-row" data-sales-return-heading><h1>Retur Penjualan</h1></div>'+penjualan_navigasi.header('retur')+'<div id="lajur-sales-returns" data-heading-in-shell="1" data-company-id="'+escape(str(active[1]),quote=True)+'">'+frontend_assets.loading_status()+'</div><noscript><p>Retur Pengiriman memerlukan JavaScript untuk menampilkan dampak sebelum Simpan. Tidak ada transaksi disimpan.</p></noscript>'+assets
    response=web._page('Retur Penjualan',body,active,frontend_header=True);response.headers['Cache-Control']='no-store';return response
