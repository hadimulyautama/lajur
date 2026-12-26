"""Staff ingress and React shell for the sales lists; Rust owns the data."""
from fastapi import APIRouter,Request
from starlette.concurrency import run_in_threadpool
from . import web,frontend_assets,penjualan_navigasi as sales,receiving_api
from .navigasi_halaman import STYLE as SECTIONS
router=APIRouter()
PROFILE=receiving_api.SALES_DOCUMENTS
API=PROFILE.prefix
TITLES={'penawaran':'Penawaran Penjualan','pemesanan':'Pemesanan Penjualan','pengiriman':'Pengiriman Penjualan','jasa':'Faktur Jasa','barang':'Faktur Barang'}
PATHS={'penawaran':'/penjualan/penawaran','pemesanan':'/penjualan/pemesanan','pengiriman':'/penjualan/pengiriman','jasa':'/penjualan','barang':'/penjualan/barang'}

def available(stage):
    """Each list keeps the switch of the module that owns it."""
    from . import penawaran,pemesanan,pengiriman,penjualan47_gate,persediaan_gate
    from .faktur_jasa_web import enabled as invoices
    switch={'penawaran':penawaran.enabled,'pemesanan':pemesanan.enabled,'pengiriman':lambda:pemesanan.enabled()and pengiriman.enabled(),'jasa':invoices,
            'barang':lambda:persediaan_gate.enabled()and penjualan47_gate.configured()}.get(stage)
    return bool(switch and switch())

@router.get(API+'/bootstrap')
async def bootstrap(request:Request):
    if not any(map(available,TITLES)):return receiving_api.error('unavailable','Penjualan belum diaktifkan.',503)
    return await run_in_threadpool(receiving_api._bootstrap,request,PROFILE)

@router.get(API)
async def documents(request:Request):
    stage=request.query_params.get('stage','')
    if stage in TITLES and not available(stage):return receiving_api.error('unavailable',TITLES[stage]+' belum diaktifkan.',503)
    return await receiving_api.proxy(request,'',PROFILE)

def _links(label,entries,current):
    # Every entry is a link so a tab can be marked without drawing the page again.
    return '<nav class="page-sections" aria-label="'+label+'"><ul>'+''.join('<li><a href="'+path+'"'+(' data-tab-current="/penjualan /penjualan/barang"'if key=='tagihan'else'')+(' aria-current="page"'if key==current else'')+'>'+title+'</a></li>'for key,path,title in entries)+'</ul></nav>'

def navigation(stage):
    invoices=('jasa','barang')
    primary=_links('Penjualan',sales.sections(),'tagihan'if stage in invoices else stage)
    types=_links('Jenis Tagihan',[('jasa','/penjualan','Faktur Jasa'),('barang','/penjualan/barang','Faktur Barang')],stage)
    return sales.STYLE+SECTIONS+'<div class="sales-tools" data-sales-nav>'+primary+'<div data-tab-paths="/penjualan /penjualan/barang"'+(''if stage in invoices else' hidden')+'><div class="sales-type-report">'+types+'</div></div></div>'

def shell(request,active,stage,*,notice=''):
    """The page carries no list data; None keeps the native list available."""
    if request.query_params.get('native')=='1'or active[1]is None or not available(stage):return None
    bundle=frontend_assets.sales_documents_markup()
    if not bundle:return None
    body=navigation(stage)+notice+'<div id="lajur-sales-documents">'+frontend_assets.loading_status()+'</div><noscript><p>Daftar ini membutuhkan JavaScript. <a href="'+PATHS[stage]+'?native=1">Buka daftar tanpa JavaScript</a>.</p></noscript>'+bundle
    response=web._page(TITLES[stage],body,active)
    response.headers['Cache-Control']='no-store';return response
