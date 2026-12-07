"""Posted conversion cost trace, using only the immutable conversion snapshot."""
from fractions import Fraction
from urllib.parse import urlencode
from . import konversi_produk as domain
from .produk_web import text,select
from .sumber_biaya import source_url
from .tampilan_tanggal import tanggal_tampil

PAGE_SIZE=20
MISSING='Tidak tersedia pada catatan ini'
STYLE="""<style>
.cost-trace{min-width:0;overflow-wrap:anywhere}.cost-trace .trace-heading>*{min-width:0;max-width:100%}
.cost-trace .trace-heading,.cost-trace .trace-paging{display:flex;flex-wrap:wrap;align-items:center;gap:16px}.cost-trace a{display:inline-flex;align-items:center;min-height:44px}.cost-trace form{max-width:42rem}.cost-trace button{margin-top:12px}.cost-trace .trace-sources{list-style:none;padding:0;display:grid;gap:16px}.cost-trace .trace-source{border:1px solid #cbd8cf;border-radius:12px;padding:16px;overflow-wrap:anywhere}.cost-trace .trace-source h3{margin-top:0;font-size:1rem}.cost-trace .trace-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:0}.cost-trace .trace-fields>div{min-width:0}.cost-trace dt{font-weight:600}.cost-trace dd{margin:4px 0}.cost-trace .trace-note{max-width:78ch}.cost-trace a:focus-visible,.cost-trace select:focus-visible{outline:3px solid #246342;outline-offset:3px}
@media(max-width:600px){.cost-trace .trace-fields{grid-template-columns:minmax(0,1fr)}}
</style>"""


def unit_cost(minor,quantity):
    """Informational rupiah/unit, exact rational rounding to six decimals."""
    try:
        amount=Fraction(str(minor));qty=Fraction(str(quantity))
        if amount.denominator!=1 or amount<0 or qty<=0:return MISSING
        scaled=amount*10000/qty
        rounded=(2*scaled.numerator+scaled.denominator)//(2*scaled.denominator)
    except (ValueError,TypeError,ZeroDivisionError):return MISSING
    whole,decimal=divmod(rounded,1000000)
    label='Rp '+format(whole,',').replace(',','.')
    if decimal:label+=','+str(decimal).zfill(6).rstrip('0')
    return ('≈ ' if scaled!=rounded else '')+label


def selection(row,material,page):
    materials=row['snapshot'].get('bahan',[])
    if not 1<=material<=len(materials):raise domain.Invalid('Bahan tidak tersedia pada konversi ini.')
    chosen=materials[material-1];sources=chosen.get('sumber') or []
    pages=max(1,(len(sources)+PAGE_SIZE-1)//PAGE_SIZE)
    if not 1<=page<=pages:raise domain.Invalid('Halaman sumber tidak tersedia. Pilih halaman pertama.')
    return chosen,sources,(page-1)*PAGE_SIZE,pages


def reconciled(material,sources):
    if not sources:return False
    try:
        return (sum((Fraction(str(c['jumlah'])) for c in sources),Fraction())==Fraction(str(material['jumlah_dasar']))
                and sum((Fraction(str(c['nilai'])) for c in sources),Fraction())==Fraction(str(material['nilai'])))
    except (KeyError,ValueError,TypeError,ZeroDivisionError):return False


def page(row,material=1,page=1):
    chosen,sources,start,pages=selection(row,material,page)
    s=row['snapshot'];base=domain.BASE+'/'+str(row['id']);url=base+'/sumber'
    average=s.get('metode')=='AVERAGE'
    title='Pool rata-rata bergerak' if average else 'Sumber biaya FIFO'
    body=STYLE+'<div class="inventory conversion cost-trace"><section class="panel"><div class="trace-heading"><h2>Biaya bahan · '+text(row['nomor'])+'</h2><a href="'+text(base)+'">Kembali ke konversi</a></div>'
    body+='<p>'+text(tanggal_tampil(row['tanggal']))+' · Gudang '+text(s['gudang']['kode'])+' · '+text(s['gudang']['nama'])+'</p><p class="trace-note">Penelusuran sumber biaya finansial yang dicatat saat konversi, bukan saldo saat ini. Pemilihan lot fisik belum tersedia.</p>'
    body+='<p class="trace-note">'+('Rata-rata bergerak memakai pool barang per gudang. Dokumen pembentuk pool adalah dokumen terakhir pembentuknya, bukan rincian seluruh pembelian atau lot dalam pool.' if average else 'FIFO mengikuti urutan sumber finansial. Transfer mempertahankan umur biaya asal; tanggal dasar biaya dapat berbeda dari tanggal dokumen terkait.')+'</p>'
    body+='<form method="get" action="'+text(url)+'">'+select('bahan','Pilih bahan',[(str(i),r['sku']+' · '+r['nama']) for i,r in enumerate(s.get('bahan',[]),1)],str(material),'aria-label="Pilih bahan"')+'<button type="submit">Tampilkan bahan</button></form>'
    body+='<h3>'+text(chosen['sku'])+' · '+text(chosen['nama'])+'</h3><p>Seluruh bahan terpilih: '+text(domain.text_number(chosen['jumlah_dasar']))+' '+text(chosen['dasar'])+' · biaya teralokasi '+domain.money(chosen['nilai'])+'. Ringkasan mencakup seluruh sumber, bukan hanya halaman ini.</p>'
    if not sources:body+='<p role="status">Rincian sumber biaya tidak tersedia pada catatan ini.</p>'
    elif not reconciled(chosen,sources):body+='<p role="alert">Rincian sumber tidak cocok dengan total bahan tersimpan. Jangan gunakan rincian ini untuk menetapkan biaya; periksa catatan konversi.</p>'
    body+='<p class="trace-note">Biaya per satuan hanya informasi; ≈ menandai pembulatan hingga enam desimal. Total biaya teralokasi menjadi acuan, bukan hasil perkalian angka per satuan yang dibulatkan.</p><ol class="trace-sources" data-record-items start="'+str(start+1)+'">'
    for n,c in enumerate(sources[start:start+PAGE_SIZE],start+1):
        origin=c.get('asal') or {};link=source_url(c);module=origin.get('modul')
        label='Saldo biaya peralihan' if module=='peralihan' else title
        body+='<li class="trace-source" data-row-key="trace:'+text(row['id'])+':'+str(material)+':'+str(n)+'"><h3>'+str(n)+'. '+text(label)+'</h3><dl class="trace-fields">'
        fields=[('Tanggal dasar biaya',tanggal_tampil(origin.get('hari_asal')) if origin.get('hari_asal') else MISSING),('Jumlah dipakai',domain.text_number(c['jumlah'])+' '+chosen['dasar']),('Biaya teralokasi',domain.money(c['nilai'])),('Biaya teralokasi per '+chosen['dasar'],unit_cost(c.get('nilai'),c.get('jumlah')))]
        body+=''.join('<div><dt>'+text(k)+'</dt><dd>'+text(v)+'</dd></div>' for k,v in fields)+'</dl>'
        if module=='peralihan':body+='<p>Saldo saat aktivasi metode; rincian pembelian atau lot historis tidak tersedia.</p>'
        caption='Pengaturan metode biaya' if module=='peralihan' else 'Dokumen pembentuk pool' if average else {'awal':'Saldo awal','pembelian':'Tagihan pembelian','transfer':'Transfer gudang','konversi':'Konversi sumber'}.get(module,'Dokumen terkait')
        body+='<p>'+('<a href="'+text(link)+'">'+text(caption)+'</a>' if link else 'Dokumen terkait: '+MISSING)+'</p></li>'
    body+='</ol>'
    if sources:body+='<p>Sumber '+str(start+1)+'–'+str(min(start+PAGE_SIZE,len(sources)))+' dari '+str(len(sources))+'.</p>'
    body+='<nav class="trace-paging" aria-label="Halaman sumber biaya">'
    for target,label in ((page-1,'Sumber sebelumnya'),(page+1,'Sumber berikutnya')):
        if 1<=target<=pages:body+='<a href="'+text(url+'?'+urlencode(dict(bahan=material,page=target)))+'">'+label+'</a>'
    return body+'</nav></section></div>'
