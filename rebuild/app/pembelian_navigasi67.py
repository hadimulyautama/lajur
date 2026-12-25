"""One gated purchasing page registry, rendered before business bootstrap."""
import os
from html import escape
from .navigasi_halaman import halaman

LINKS=(('penawaran','/pembelian?tab=penawaran','Penawaran'),
       ('pemesanan','/pembelian?tab=pemesanan','Pemesanan'),
       ('tagihan','/pembelian/tagihan','Tagihan'))


def destinations():
    """Presentation of existing feature gates; never grants data/action access."""
    from .aset_gate62 import enabled
    links=list(LINKS if enabled() else tuple(row for row in LINKS if row[0] not in ('penawaran','pemesanan')))
    if os.getenv('LAJUR_RECEIVING_ENABLED')=='1':
        links.insert(next(i for i,x in enumerate(links)if x[0]=='tagihan'),('penerimaan','/pembelian/penerimaan','Penerimaan'))
    if os.getenv('LAJUR_PURCHASING69_ENABLED')=='1':
        links=[(key,'/pembelian/penyelesaian/tagihan'if key=='tagihan'else url,label)for key,url,label in links]
        index=next(i+1 for i,x in enumerate(links)if x[0]=='tagihan')
        extra=[]
        if os.getenv('LAJUR_SUPPLIER_MONEY71_ENABLED')=='1':
            extra.append(('pembayaran','/pembelian/penyelesaian/uangsupplier','Pembayaran & DP'))
        extra.append(('retur','/pembelian/penyelesaian/retur','Retur'))
        links[index:index]=extra
    return tuple(links)


def nav(stage):
    if stage=='utang':return ''  # General reports belong to the Laporan catalogue.
    links=destinations()
    # Current destinations remain native links so the same SSR nodes can receive
    # an active-state update on an internal React navigation, without a second registry.
    html=halaman('Halaman Pembelian',links,'',show_title=False)
    html=html.replace('<nav ','<nav data-purchase-navigation ',1)
    for key,url,_ in links:
        anchor='<a href="'+escape(url,quote=True)+'"'
        attrs=' data-purchase-stage="'+escape(key,quote=True)+'"'+(' aria-current="page"'if key==stage else'')
        html=html.replace(anchor,anchor+attrs,1)
    return html+'<style>[data-purchase-navigation] [aria-current="page"]>span[aria-hidden="true"]{display:none}</style>'


def asset_nav(stage,*,hidden):
    from .pembelian_aset65 import STAGES
    html=halaman('Tahap Pembelian Aset',tuple((key,'/pembelian-aset?tab='+key,label)for key,label in STAGES),'',show_title=False)
    html=html.replace('<nav ','<nav data-asset-navigation'+(' hidden'if hidden else'')+' ',1)
    for key,_ in STAGES:
        anchor='<a href="/pembelian-aset?tab='+key+'"'
        html=html.replace(anchor,anchor+' data-asset-stage="'+key+'"'+(' aria-current="page"'if key==stage and not hidden else''),1)
    return html


def shell(stage,context=None,*,asset=False):
    """Keep the native heading and one navigation outside the React mount.

    No general asset/script bundle is injected: each workspace retains its
    existing entry point, and its bridge owns internal route breadcrumbs.
    When both purchase categories are open, the other category's stages wait
    hidden in the same shell so changing category needs no new page either.
    """
    from . import header_navigasi
    with header_navigasi.page_context('/pembelian-aset'if asset else'/pembelian'):
        heading=header_navigasi.page_header('Pembelian')
    label=context or next((title for key,_,title in destinations() if key==stage),'Dokumen')
    sections=header_navigasi.purchase_sections()
    goods=nav('')if asset and sections else''if asset else nav(stage)
    if asset:goods=goods.replace('<nav data-purchase-navigation ','<nav data-purchase-navigation hidden ',1)
    assets=asset_nav(stage,hidden=not asset)if asset or sections else''
    return '<section data-purchase-shell>'+heading+sections+goods+assets+'<p data-purchase-context aria-live="polite">'+escape('Aset Tetap'if asset else label)+'</p><style>[data-purchase-shell] nav[hidden]{display:none}</style></section>'
