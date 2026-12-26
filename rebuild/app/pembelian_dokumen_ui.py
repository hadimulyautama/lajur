"""Supplier goods editor. Rendering only; no hidden register creation."""
from html import escape
from decimal import Decimal, ROUND_HALF_UP
from . import pembelian_dokumen as domain,aset_ui_web as ui

STYLE='''<style>.supplier-goods button[hidden]{display:none!important}.supplier-goods{max-width:1050px}.supplier-goods .document-meta{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}.supplier-goods fieldset{min-width:0;border:1px solid var(--line);border-radius:12px;padding:18px;margin:18px 0}.supplier-goods>fieldset.document-fields{border:0;padding:0;margin:0}.supplier-goods legend{font-weight:700;padding:0 6px}.supplier-goods .goods-main{display:grid;grid-template-columns:minmax(160px,2fr) repeat(3,minmax(80px,1fr)) minmax(110px,1fr);gap:12px;align-items:end}.supplier-goods textarea{display:block;width:100%;min-height:80px;border:1px solid var(--line);border-radius:9px;padding:10px;font:inherit;background:var(--surface);color:var(--ink)}.supplier-goods details{margin-top:14px}.supplier-goods summary{cursor:pointer;min-height:44px;display:flex;align-items:center;color:var(--link)}.supplier-goods .goods-optional{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.supplier-goods .row-actions{margin-top:12px;display:flex;justify-content:flex-end}.supplier-goods .document-footer{display:flex;gap:12px;align-items:center;flex-wrap:wrap}.supplier-goods .document-total{text-align:right;padding:18px 0;font-weight:700;font-size:20px;font-variant-numeric:tabular-nums}.supplier-goods output{display:block;min-height:46px;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}.supplier-goods .secondary{background:var(--surface);color:var(--link);border:1px solid var(--line)}.supplier-goods .field-error{color:var(--alert)}.supplier-goods [aria-invalid=true]{border:2px solid var(--alert)}@media(max-width:760px){.supplier-goods .document-meta,.supplier-goods .goods-main,.supplier-goods .goods-optional{grid-template-columns:minmax(0,1fr)}.supplier-goods fieldset{padding:14px}.supplier-goods .document-total{text-align:left}.supplier-goods .document-footer>*{flex:1;min-width:140px}.supplier-goods input,.supplier-goods select,.supplier-goods textarea{font-size:16px}.supplier-goods .goods-main label:first-child{font-weight:650}}</style>'''


def h(value):return escape(str(value),quote=True)
def hidden(name,value):return '<input type="hidden" name="'+h(name)+'" value="'+h(value)+'">'


def editor(doc,values,suppliers,record,*,error='',field='',uncertain=False):
    kind=values['jenis'];base=domain.BASES[kind];raw=values['raw'];body=STYLE+ui.STYLE
    # Required record argument is the current DB read, including every error/retry render.
    source_locked=bool(record and record['snapshot'].get('asal_penawaran'))
    body+='<p class="asset-note" role="note">'+h(domain.CONVERSION_LIMIT)+'</p>'
    title={'penawaran':'Penawaran','pesanan':'Pesanan','pembelian':'Pembelian'}[kind]
    row_totals=[]
    for index,row in enumerate(raw['item']):
        try:
            quantity=domain.number(row.get('jumlah',''),'item.'+str(index)+'.jumlah',6,Decimal('1000000000'),positive=True)
            price=domain.number(row.get('harga',''),'item.'+str(index)+'.harga',2,Decimal('9999999999999.99'))
            row_totals.append(int((quantity*price*100).quantize(Decimal(1),rounding=ROUND_HALF_UP)))
        except domain.Invalid:row_totals.append(None)
    total_text=ui.money(sum(row_totals))if all(x is not None for x in row_totals)else'Lengkapi jumlah dan harga'
    if error:body+='<p role="alert" tabindex="-1" id="document-error">'+h(error)+'</p>'
    if uncertain:body+=ui.recovery(base+'/status/'+values['permintaan'])
    body+='<form class="supplier-goods" method="post" action="'+base+'/'+h(doc)+'/simpan"'+(' data-uncertain="1"'if uncertain else'')+'>'
    # The first submit is the safe default for Enter, not a row-removal button.
    body+='<button type="submit" name="aksi" value="simpan" hidden aria-hidden="true" tabindex="-1">Simpan</button>'
    for name in('csrf','company','permintaan','event','revisi','jenis','alasan'):body+=hidden(name,values[name])
    body+='<fieldset class="document-fields" aria-label="Isian dokumen"'+(' disabled'if uncertain else'')+'><fieldset><legend>Pemasok dan dokumen</legend>'
    lookup=(hidden('pemasok',raw.get('pemasok',''))+'<p><strong>Pemasok:</strong> '+h(record['snapshot']['pemasok']['nama'])+'</p>'if source_locked else ui.lookup('pemasok','Pemasok',suppliers['items'],raw.get('pemasok','')))
    lookup=lookup.replace('>Sebelumnya<','>Pilihan pemasok sebelumnya<').replace('>Berikutnya<','>Pilihan pemasok berikutnya<')
    if not suppliers.get('more'):lookup=lookup.replace('data-lookup-next>','data-lookup-next disabled>')
    body+=lookup+'<p>Nomor Lajur diberikan otomatis saat tersimpan.</p><div class="document-meta">'
    def control(name,label,value,*,required=False,multiline=False,attrs=''):
        bad=' aria-invalid="true"'if name==field else''
        label='<label>'+h(label)
        limit=1000 if name.endswith(('.spesifikasi','.deskripsi'))else 2000
        if multiline:return label+'<textarea name="'+h(name)+'" maxlength="'+str(limit)+'"'+bad+'>'+h(value)+'</textarea></label>'
        return label+'<input name="'+h(name)+'" value="'+h(value)+'"'+(' required'if required else'')+bad+' '+attrs+'></label>'
    from .isian_tanggal import field as date_field,STYLE as DATE_STYLE,SCRIPT as DATE_SCRIPT
    body+=DATE_STYLE+date_field('tanggal','Tanggal dokumen',raw.get('tanggal',''),prefix='supplier-date',help_id='supplier-date-help')
    for name,label in(('nomor_pemasok','Nomor dokumen pemasok (opsional)'),('berlaku_sampai','Berlaku sampai (opsional)'),('termin','Termin (opsional)'),('referensi','Referensi (opsional)')):
        body+=control(name,label,(ui.day(raw[name])if name=='berlaku_sampai'and raw.get(name)else raw.get(name,'')),attrs='maxlength="'+('80'if name=='termin'else'10'if name=='berlaku_sampai'else'160')+'"'+(' placeholder="DD-MM-YYYY atau kosong"'if name=='berlaku_sampai'else''))
    body+='</div><p id="supplier-date-help">Tanggal ditampilkan tanggal-bulan-tahun.</p>'+DATE_SCRIPT+'</fieldset><h2>'+('Barang yang ditawarkan'if kind=='penawaran'else'Barang yang dibeli'if kind=='pembelian'else'Barang yang dipesan')+'</h2><p>Gunakan titik atau koma untuk desimal (contoh1.5 atau1,5), tanpa pemisah ribuan.</p>'
    for index,row in enumerate(raw['item']):
        prefix='item.'+str(index)+'.';body+='<fieldset data-goods-row><legend>Barang '+str(index+1)+'</legend>'
        for name in('id','produk'):body+=hidden(prefix+name,row.get(name,''))
        body+='<div class="goods-main">'
        for name,label in(('nama','Nama barang baru'),('jumlah','Jumlah'),('satuan','Satuan'),('harga','Harga satuan (Rp)')):
            body+=control(prefix+name,label,row.get(name,''),required=True,attrs=('inputmode="decimal" data-goods-'+name if name in('jumlah','harga')else'maxlength="'+('40'if name=='satuan'else'160')+'"')+(' readonly'if source_locked and name in('jumlah','satuan')else''))
        body+='<label>Jumlah harga<output data-goods-subtotal>'+h(ui.money(row_totals[index])if row_totals[index]is not None else'—')+'</output></label></div><details'+(' open'if field.startswith(prefix)and field.split('.')[-1]in('jenis','merek','model','spesifikasi','deskripsi')else'')+'><summary>Atribut dan deskripsi (opsional)</summary><div class="goods-optional">'
        for name,label in(('jenis','Jenis'),('merek','Merek'),('model','Model'),('spesifikasi','Spesifikasi'),('deskripsi','Deskripsi')):
            body+=control(prefix+name,label,row.get(name,''),multiline=name in('spesifikasi','deskripsi'),attrs='maxlength="80"')
        body+='</div></details><div class="row-actions"><button class="secondary" type="submit" name="aksi" value="hapus_baris.'+str(index)+'" formnovalidate'+(' disabled'if uncertain or source_locked or len(raw['item'])==1 else'')+'>Hapus baris '+str(index+1)+'</button></div></fieldset>'
    body+=control('pesan','Catatan (opsional)',raw.get('pesan',''),multiline=True)
    body+='<div class="document-total">Total harga: <output data-goods-total aria-live="polite">'+h(total_text)+'</output></div><p>Harga '+title+' belum menetapkan pajak atau nilai kapitalisasi. Menyimpan dokumen ini belum menambah aset, stok, utang atau jurnal.</p>'
    body+='</fieldset><div class="document-footer"><button type="submit" name="aksi" value="simpan">'+('Coba Simpan dengan request yang sama'if uncertain else'Simpan '+title)+'</button>'
    # Close disabled fieldset independently: all original controls must stay frozen during recovery.
    # Input data is supplied as hidden controls only for the exact retry, not replaced by new IDs.
    body+='<button class="secondary" type="submit" name="aksi" value="tambah_baris" formnovalidate'+(' disabled'if uncertain or source_locked or len(raw['item'])>=domain.MAX_ITEMS else'')+'>Tambah baris barang</button><a data-nav-cancel class="action secondary" href="'+base+('/dokumen/'+str(doc)if record else'')+'?tab='+{'penawaran':'penawaran','pesanan':'pemesanan','pembelian':'tagihan'}[kind]+'">Batal</a></div>'
    if uncertain:
        for name in domain.HEADER-{'item'}:body+=hidden(name,raw.get(name,''))
        for i,row in enumerate(raw['item']):
            for name in domain.ITEM:body+=hidden('item.'+str(i)+'.'+name,row.get(name,''))
    return body+'</form>'+SCRIPT+(ui.LOOKUP_SCRIPT if not uncertain else'')


SCRIPT=r'''<script>(()=>{for(const form of document.querySelectorAll('.supplier-goods')){
 function scaled(value,places){value=value.replace(',','.');if(!new RegExp('^[0-9]{1,16}(?:[.][0-9]{1,'+places+'})?$').test(value))return null;const[a,b='']=value.split('.');return BigInt(a)*10n**BigInt(places)+BigInt(b.padEnd(places,'0'));}
 function money(value){const whole=value/100n,part=value%100n;return 'Rp'+new Intl.NumberFormat('id-ID').format(whole)+(part?','+String(part).padStart(2,'0'):'');}
 function update(){let total=0n,valid=true;for(const row of form.querySelectorAll('[data-goods-row]')){const q=scaled(row.querySelector('[data-goods-jumlah]').value,6),p=scaled(row.querySelector('[data-goods-harga]').value,2),out=row.querySelector('[data-goods-subtotal]');if(q===null||p===null||q===0n){valid=false;out.textContent='—';continue;}const minor=(q*p+500000n)/1000000n;total+=minor;out.textContent=money(minor);}form.querySelector('[data-goods-total]').textContent=valid?money(total):'Lengkapi jumlah dan harga';}
 form.addEventListener('input',update);update();
 const invalid=form.querySelector('[aria-invalid="true"]');if(invalid){const group=invalid.closest('details');if(group)group.open=true;invalid.setAttribute('aria-describedby','document-error');invalid.focus();}
}})();</script>'''
