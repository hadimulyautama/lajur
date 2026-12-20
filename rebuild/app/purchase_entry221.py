"""Read-only purchasing entry presentation. No financial writer or data queries."""
from html import escape
import json
from uuid import UUID
from fastapi import HTTPException
from . import frontend_assets

def options():
    from . import aset_gate62, persediaan_gate, pembelian_navigasi67, web
    rows=[]
    if persediaan_gate.enabled():
        destinations=pembelian_navigasi67.destinations()
        target=next((url for key,url,_ in destinations if key=='penawaran'),None)
        if target is None:
            target=next(url for key,url,_ in destinations if key=='tagihan')
        rows.append(dict(id='inventory',read=True,href=target,label='Barang Persediaan',description='Pembelian barang yang masuk persediaan.'))
    if aset_gate62.enabled():
        rows.append(dict(id='fixed_asset',read=True,href='/pembelian-aset',label='Aset Tetap',description='Pembelian peralatan, kendaraan atau aset lainnya.'))
    if web._posting_enabled():
        rows.append(dict(id='expense',read=True,href='/biaya',label='Biaya / Jasa',description='Alur Biaya yang sudah tersedia. Invoice jasa belum dibayar belum tersambung di halaman ini.'))
    return rows

def config(active, rows):
    if active[1] is None:raise HTTPException(403, 'Perusahaan tidak tersedia.')
    return dict(actor_id=str(UUID(str(active[0]))),company_id=str(UUID(str(active[1]))),
                choices=[dict(id=x['id'],read=x['read'],href=x['href'])for x in rows])

def render(active, rows):
    value=config(active,rows)
    fallback='<section class="purchase-entry" aria-label="Kategori Pembelian"><p class="entry-intro">Pilih jenis kebutuhan untuk membuka alur yang sesuai.</p><nav class="entry-grid" aria-label="Pilih kategori pembelian">'
    for row in rows:
        fallback+='<a class="entry-card" href="'+escape(row['href'],quote=True)+'"><span class="entry-content"><strong>'+escape(row['label'])+'</strong><span>'+escape(row['description'])+'</span></span></a>'
    fallback+='</nav>'
    if any(row['id']=='expense'for row in rows):
        fallback+='<p class="entry-footnote">Biaya / Jasa membuka alur Biaya yang sudah ada. Satu tagihan campuran Barang, Aset dan Jasa belum tersedia.</p>'
    fallback+='</section>'
    data=json.dumps(value,separators=(',',':')).replace('<','\\u003c')
    return '<div id="lajur-purchase-entry">'+fallback+'</div><script id="lajur-purchase-entry-config" type="application/json">'+data+'</script>'+frontend_assets.purchase_entry_markup()
