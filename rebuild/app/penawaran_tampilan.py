"""Quote facade over the shared commercial renderer."""
from . import penawaran as domain
from .komersial_tampilan import (CommercialView,STYLE,money,hidden,field,select,textarea,picker,item_editor,error_name,_meta,_lines)
from .penawaran_client import SCRIPT
BASE=domain.BASE
_view=CommercialView(domain,SCRIPT,label='Penawaran',group='penawaran')
impact=_view.impact
editor=_view.editor
def detail(record,history,csrf,company):
    html=_view.detail(record,history,csrf,company)
    from . import pemesanan
    if pemesanan.enabled()and record['status']=='diterima'and not record.get('historical'):
        from .produk_web import text
        html+='<section class="panel"><h3>Lanjutkan ke Pemesanan</h3><p>Salin versi penawaran yang diterima ke pemesanan baru; stok dan jurnal belum berubah.</p><a class="action" href="'+pemesanan.BASE+'/baru?penawaran='+text(record['id'])+'&amp;versi='+text(record['revisi'])+'">Buat Pemesanan</a></section>'
    return html
confirm_delete=_view.confirm_delete
header=_view.header
listing=_view.listing
