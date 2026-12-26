"""Authenticated React workspace; no financial mutation or independent identity."""
import os,re
from fastapi import APIRouter,HTTPException,Request
from . import web,frontend_assets,pembelian_navigasi67,aset_gate62
router=APIRouter();BASE='/pembelian/penyelesaian'
ID='[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
KIND='(?:invoice|return|refund)'
ASSET_ORIGIN=re.compile('/pembelian-aset/(?:dokumen/)?'+ID+'(?:[?#].*)?')

@router.get(BASE)
@router.get(BASE+'/{rest:path}')
def page(request:Request,rest:str=''):
    if os.getenv('LAJUR_PURCHASING69_ENABLED')!='1':raise HTTPException(404,'Tidak tersedia.')
    if not re.fullmatch('(?:|tagihan|retur|refund|sumber/'+KIND+'|baru/'+KIND+'/'+ID+'|baru/asset_receipt/'+ID+'|dokumen/'+ID+'(?:/(?:ubah|hapus|duplikat))?|dp/pesanan/'+ID+'(?:/baru/(?:advance|allocation))?|dp/dokumen/'+ID+'(?:/(?:ubah|hapus))?|uangsupplier(?:/baru/(?:advance_refund|batch_payment|direct_goods_advance|direct_goods_allocation)|/dokumen/'+ID+'(?:/(?:ubah|hapus))?)?)',rest):raise HTTPException(404,'Halaman tidak ditemukan.')
    if rest.startswith('dp/')and os.getenv('LAJUR_PURCHASING70_ENABLED')!='1':raise HTTPException(404,'Tidak tersedia.')
    if rest.startswith('uangsupplier')and os.getenv('LAJUR_SUPPLIER_MONEY71_ENABLED')!='1':raise HTTPException(404,'Tidak tersedia.')
    active=web._session(request)
    if active[1]is None:raise HTTPException(403,'Pilih perusahaan terlebih dahulu.')
    assets=frontend_assets.purchasing_markup()
    if not assets:raise HTTPException(503,'Halaman Pembelian belum tersedia. Tidak ada perubahan disimpan.')
    stage='penerimaan' if rest.startswith('baru/asset_receipt/') else 'tagihan' if rest in ('','tagihan') or rest.startswith(('sumber/invoice','baru/invoice/')) else 'retur' if rest in ('retur','refund') or rest.startswith(('sumber/return','sumber/refund','baru/return/','baru/refund/')) else 'tagihan' if rest.startswith('uangsupplier/') else 'pemesanan' if rest.startswith('dp/') else ''
    # Shared pages opened from an asset purchase keep its tabs from the first
    # paint; the page then confirms this from the document's own sources.
    shared=rest.startswith(('uangsupplier/','baru/return/'))and bool(ASSET_ORIGIN.fullmatch(request.query_params.get('from','')[:1400]))
    asset=(shared or rest.startswith('baru/asset_receipt/'))and aset_gate62.enabled()
    if shared:stage='tagihan'
    body=pembelian_navigasi67.shell(stage,'Uang muka pemasok' if rest.startswith('dp/') else 'Pembayaran pemasok' if rest.startswith('uangsupplier') else None,asset=asset)+'<div id="lajur-purchasing">'+frontend_assets.loading_status()+'</div><noscript><p>Tagihan dari penerimaan dan Retur membutuhkan JavaScript. Tidak ada transaksi disimpan. Aktifkan JavaScript untuk melanjutkan.</p><p><a href="/pembelian/tagihan?native=1">Buka tagihan langsung tanpa JavaScript</a>. Daftar ini hanya memuat tagihan langsung.</p></noscript>'+assets
    response=web._page('Pembelian',body,active,frontend_header=True);response.headers['Cache-Control']='no-store';return response
