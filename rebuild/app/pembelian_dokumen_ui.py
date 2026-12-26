"""Supplier goods editor. Rendering only; no hidden register creation."""
from html import escape
from decimal import Decimal, ROUND_HALF_UP
from . import pembelian_dokumen as domain,aset_ui_web as ui

STYLE='''<style>.supplier-goods button[hidden]{display:none!important}.supplier-goods{max-width:1050px}.supplier-goods .document-meta{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}.supplier-goods fieldset{min-width:0;border:1px solid var(--line);border-radius:12px;padding:18px;margin:18px 0}.supplier-goods>fieldset.document-fields{border:0;padding:0;margin:0}.supplier-goods legend{font-weight:700;padding:0 6px}.supplier-goods .goods-main{display:grid;grid-template-columns:minmax(160px,2fr) repeat(3,minmax(80px,1fr)) minmax(110px,1fr);gap:12px;align-items:end}.supplier-goods textarea{display:block;width:100%;min-height:80px;border:1px solid var(--line);border-radius:9px;padding:10px;font:inherit;background:var(--surface);color:var(--ink)}.supplier-goods details{margin-top:14px}.supplier-goods summary{cursor:pointer;min-height:44px;display:flex;align-items:center;color:var(--link)}.supplier-goods .goods-optional{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.supplier-goods .row-actions{margin-top:12px;display:flex;justify-content:flex-end}.supplier-goods .document-footer{display:flex;gap:12px;align-items:center;flex-wrap:wrap}.supplier-goods .document-total{text-align:right;padding:18px 0;font-weight:700;font-size:20px;font-variant-numeric:tabular-nums}.supplier-goods output{display:block;min-height:46px;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}.supplier-goods .secondary{background:var(--surface);color:var(--link);border:1px solid var(--line)}.supplier-goods .field-error{color:var(--alert)}.supplier-goods [aria-invalid=true]{border:2px solid var(--alert)}@media(max-width:760px){.supplier-goods .document-meta,.supplier-goods .goods-main,.supplier-goods .goods-optional{grid-template-columns:minmax(0,1fr)}.supplier-goods fieldset{padding:14px}.supplier-goods .document-total{text-align:left}.supplier-goods .document-footer>*{flex:1;min-width:140px}.supplier-goods input,.supplier-goods select,.supplier-goods textarea{font-size:16px}.supplier-goods .goods-main label:first-child{font-weight:650}}</style>'''


def h(value):return escape(str(value),quote=True)
def hidden(name,value):return '<input type="hidden" name="'+h(name)+'" value="'+h(value)+'">'


ACTIONS=dict(buat='Dibuat',ubah='Diubah',pesan='Dibuat dari Penawaran',setujui='Disetujui',tolak='Ditolak',batal='Dibatalkan',hapus='Dihapus')
TITLES={'penawaran':'Penawaran','pesanan':'Pemesanan','pembelian':'Pembelian Langsung'}
BLANK='baris-baru'  # Row number placeholder in the blank row the browser clones.
LAYOUT="""<style>.asset-goods .document-head{display:grid;grid-template-columns:minmax(0,2fr) minmax(180px,1fr);gap:16px;align-items:start}.asset-goods .document-meta{grid-template-columns:repeat(2,minmax(0,1fr))}.asset-goods fieldset[data-goods-row]{border:0;border-top:1px solid var(--line);border-radius:0;padding:14px 0;margin:0}.asset-goods fieldset[data-goods-row]>legend{font-size:14px;padding:0 8px 0 0}.asset-goods fieldset[data-goods-row]{margin-top:14px}.asset-goods select{min-height:46px}.asset-goods .goods-main{align-items:start}.asset-goods .goods-main output{display:flex;align-items:center;font-weight:700}.asset-goods details{margin:0}.asset-goods summary{flex-wrap:wrap}.asset-goods summary small{color:var(--muted);margin-left:8px}.asset-goods .document-total{padding:14px 0}.asset-goods .document-total output{display:inline;min-height:0}.asset-goods .document-note{font-size:13px;color:var(--muted)}
@media(max-width:760px){.asset-goods .document-head,.asset-goods .document-meta{grid-template-columns:minmax(0,1fr)}.asset-goods .goods-main{grid-template-columns:repeat(2,minmax(0,1fr))}.asset-goods .goods-main>:first-child{grid-column:1/-1}.asset-goods .document-footer>*{flex:1 1 100%;text-align:center}}</style>"""


def _total(raw):
    """Displayed amounts only; the server recomputes what is stored."""
    amounts=[]
    for index,row in enumerate(raw['item']):
        try:
            quantity=domain.number(row.get('jumlah',''),'item.'+str(index)+'.jumlah',6,Decimal('1000000000'),positive=True)
            price=domain.number(row.get('harga',''),'item.'+str(index)+'.harga',2,Decimal('9999999999999.99'))
            amounts.append(int((quantity*price*100).quantize(Decimal(1),rounding=ROUND_HALF_UP)))
        except domain.Invalid:amounts.append(None)
    return amounts,ui.money(sum(amounts))if all(x is not None for x in amounts)else'Lengkapi jumlah dan harga'


def _control(name,label,value,*,field='',required=False,multiline=False,attrs=''):
    bad=' aria-invalid="true" aria-describedby="document-error"'if name==field else''
    if multiline:return '<label>'+h(label)+'<textarea name="'+h(name)+'" maxlength="'+('1000'if name.endswith(('.spesifikasi','.deskripsi'))else'2000')+'"'+bad+'>'+h(value)+'</textarea></label>'
    return '<label>'+h(label)+'<input name="'+h(name)+'" value="'+h(value)+'"'+(' required'if required else'')+bad+' '+attrs+'></label>'


def _row(index,row,*,amount=None,many=False,locked=False,field=''):
    prefix='item.'+str(index)+'.';body='<fieldset data-goods-row data-row-index="'+str(index)+'"><legend>'+('Barang '+str(index+1)if many else'Barang')+'</legend>'
    for name in('id','produk'):body+=hidden(prefix+name,row.get(name,''))
    body+='<div class="goods-main">'
    for name,label in(('nama','Nama barang'),('jumlah','Jumlah'),('satuan','Satuan'),('harga','Harga satuan (Rp)')):
        body+=_control(prefix+name,label,row.get(name,''),field=field,required=True,attrs=('inputmode="decimal" data-goods-'+name if name in('jumlah','harga')else'maxlength="'+('40'if name=='satuan'else'160')+'"')+(' readonly'if locked and name in('jumlah','satuan')else''))
    extra=('jenis','merek','model','spesifikasi','deskripsi')
    body+='<label>Jumlah harga<output data-goods-subtotal>'+h(ui.money(amount)if amount is not None else'—')+'</output></label></div><details'+(' open'if any(row.get(x)or field==prefix+x for x in extra)else'')+'><summary>Rincian barang <small>jenis, merek, model, spesifikasi, deskripsi</small></summary><div class="goods-optional">'
    for name,label in(('jenis','Jenis'),('merek','Merek'),('model','Model'),('spesifikasi','Spesifikasi'),('deskripsi','Deskripsi')):
        body+=_control(prefix+name,label,row.get(name,''),field=field,multiline=name in('spesifikasi','deskripsi'),attrs='maxlength="80"')
    body+='</div></details>'
    if many and not locked:body+='<div class="row-actions"><button class="secondary" type="submit" name="aksi" value="hapus_baris.'+str(index)+'" formnovalidate>Hapus barang '+str(index+1)+'</button></div>'
    return body+'</fieldset>'


def editor(doc,values,suppliers,record,*,error='',field='',uncertain=False):
    from .isian_tanggal import field as date_field,STYLE as DATE_STYLE,SCRIPT as DATE_SCRIPT
    from .pembelian_dokumen_form import blank_item
    kind=values['jenis'];base=domain.BASES[kind];raw=values['raw'];title=TITLES[kind];rows=raw['item']
    # Required record argument is the current DB read, including every error/retry render.
    locked=bool(record and record['snapshot'].get('asal_penawaran'));amounts,total=_total(raw)
    body=STYLE+ui.STYLE+LAYOUT+DATE_STYLE+'<h2>'+('Ubah 'if record else'Tambah ')+title+'</h2>'
    if locked:body+='<p class="asset-note" role="note">'+h(domain.CONVERSION_LIMIT)+'</p>'
    if error:body+='<p role="alert" tabindex="-1" id="document-error">'+h(error)+'</p>'
    if uncertain:body+=ui.recovery(base+'/status/'+values['permintaan'])
    body+='<form class="supplier-goods asset-goods" method="post" action="'+base+'/'+h(doc)+'/simpan"'+(' data-uncertain="1"'if uncertain else'')+'>'
    # The first submit is the safe default for Enter, not a row-removal button.
    body+='<button type="submit" name="aksi" value="simpan" hidden aria-hidden="true" tabindex="-1">Simpan</button>'
    for name in('csrf','company','permintaan','event','revisi','jenis','alasan'):body+=hidden(name,values[name])
    body+='<fieldset class="document-fields" aria-label="Isian dokumen"'+(' disabled'if uncertain else'')+'><div class="document-head">'
    if locked:body+='<div>'+hidden('pemasok',raw.get('pemasok',''))+'<p>Pemasok<br><strong>'+h(record['snapshot']['pemasok']['nama'])+'</strong></p></div>'
    else:
        lookup=ui.lookup('pemasok','Pemasok',suppliers['items'],raw.get('pemasok','')).replace('>Sebelumnya<','>Pilihan pemasok sebelumnya<').replace('>Berikutnya<','>Pilihan pemasok berikutnya<')
        if not suppliers.get('more'):lookup=lookup.replace('data-lookup-next>','data-lookup-next disabled>')
        if field=='pemasok':lookup=lookup.replace('name="pemasok"','name="pemasok" aria-invalid="true" aria-describedby="document-error"')
        body+=lookup
    body+=date_field('tanggal','Tanggal',raw.get('tanggal',''),prefix='supplier-date',help_id='supplier-date-help',error=error if field=='tanggal'else None)+'<span id="supplier-date-help" hidden>Tanggal, bulan, tahun.</span></div>'
    for index,row in enumerate(rows):body+=_row(index,row,amount=amounts[index],many=len(rows)>1,locked=locked,field=field)
    body+='<div class="row-actions"><button class="secondary" type="submit" name="aksi" value="tambah_baris" formnovalidate'+(' disabled'if uncertain or locked or len(rows)>=domain.MAX_ITEMS else'')+'>Tambah barang</button></div>'
    quote=kind=='penawaran';more=[*([('berlaku_sampai','Berlaku sampai (DD-MM-YYYY)',10)]if quote else[]),('nomor_pemasok','Nomor dokumen pemasok',160),('termin','Termin pembayaran',80),('referensi','Referensi',160)]
    shown=any(raw.get(key)or field==key for key in('pesan',*(x[0]for x in more)))
    body+='<details data-optional-details'+(' open'if shown else'')+'><summary>Detail tambahan <small>'+('berlaku sampai, 'if quote else'')+'nomor dokumen pemasok, termin, referensi, catatan</small></summary><div class="document-meta">'
    for name,label,limit in more:body+=_control(name,label,ui.day(raw[name])if name=='berlaku_sampai'and raw.get(name)else raw.get(name,''),field=field,attrs='maxlength="'+str(limit)+'"')
    if not quote:body+=hidden('berlaku_sampai',raw.get('berlaku_sampai',''))
    body+='</div>'+_control('pesan','Catatan',raw.get('pesan',''),field=field,multiline=True)+'</details>'
    body+='<div class="document-total">Total harga: <output data-goods-total aria-live="polite">'+h(total)+'</output></div></fieldset>'
    # Close disabled fieldset independently: all original controls must stay frozen during recovery.
    # Input data is supplied as hidden controls only for the exact retry, not replaced by new IDs.
    body+='<div class="document-footer"><button type="submit" name="aksi" value="simpan">'+('Coba Simpan dengan request yang sama'if uncertain else'Simpan '+title)+'</button><a data-nav-cancel class="action secondary" href="'+base+('/dokumen/'+str(doc)if record else'')+'?tab='+{'penawaran':'penawaran','pesanan':'pemesanan','pembelian':'tagihan'}[kind]+'">Batal</a></div><p class="document-note">Nomor diberikan otomatis. Harga belum menetapkan pajak atau nilai aset. Belum menambah aset, stok, utang, atau jurnal.</p>'
    if uncertain:
        for name in domain.HEADER-{'item'}:body+=hidden(name,raw.get(name,''))
        for i,row in enumerate(rows):
            for name in domain.ITEM:body+=hidden('item.'+str(i)+'.'+name,row.get(name,''))
    body+='</form>'
    # Adding a row clones this blank one in place; without JavaScript the button still posts.
    if not uncertain and not locked:body+='<template data-goods-blank>'+_row(BLANK,blank_item())+'</template>'
    return body+DATE_SCRIPT+(SCRIPT+ui.LOOKUP_SCRIPT if not uncertain else'')


SCRIPT=r"""<script>(()=>{for(const form of document.querySelectorAll('.supplier-goods')){
 if(form.dataset.ready)continue;form.dataset.ready='1';
 const rows=()=>[...form.querySelectorAll('[data-goods-row]')],field=(row,key)=>row.querySelector('[name="item.'+row.dataset.rowIndex+'.'+key+'"]');
 function scaled(value,places){value=value.replace(',','.');if(!new RegExp('^[0-9]{1,16}(?:[.][0-9]{1,'+places+'})?$').test(value))return null;const[a,b='']=value.split('.');return BigInt(a)*10n**BigInt(places)+BigInt(b.padEnd(places,'0'));}
 function money(value){const whole=value/100n,part=value%100n;return 'Rp'+new Intl.NumberFormat('id-ID').format(whole)+(part?','+String(part).padStart(2,'0'):'');}
 function update(){let total=0n,valid=true;for(const row of rows()){const q=scaled(row.querySelector('[data-goods-jumlah]').value,6),p=scaled(row.querySelector('[data-goods-harga]').value,2),out=row.querySelector('[data-goods-subtotal]');if(q===null||p===null||q===0n){valid=false;out.textContent='—';continue;}const minor=(q*p+500000n)/1000000n;total+=minor;out.textContent=money(minor);}form.querySelector('[data-goods-total]').textContent=valid?money(total):'Lengkapi jumlah dan harga';}
 // Row numbers live in names and button values; the server expects them contiguous.
 function renumber(row,to){const from='item.'+row.dataset.rowIndex+'.';row.dataset.rowIndex=String(to);for(const e of row.querySelectorAll('[name^="item."]'))e.name='item.'+to+'.'+e.name.slice(from.length);}
 const add=form.querySelector('[name="aksi"][value="tambah_baris"]'),blank=form.parentNode.querySelector('template[data-goods-blank]');
 function relabel(){const all=rows();all.forEach((row,i)=>{renumber(row,i);row.querySelector('legend').textContent=all.length>1?'Barang '+(i+1):'Barang';let remove=row.querySelector('[value^="hapus_baris."]');if(all.length===1){remove?.parentNode.remove();return;}
   if(!remove){const actions=document.createElement('div');actions.className='row-actions';remove=document.createElement('button');remove.type='submit';remove.name='aksi';remove.className='secondary';remove.formNoValidate=true;actions.append(remove);row.append(actions);}remove.value='hapus_baris.'+i;remove.textContent='Hapus barang '+(i+1);});add.disabled=all.length>=40;update();}
 function focusRow(row){row.scrollIntoView({block:'center'});field(row,'nama').focus({preventScroll:true});}
 if(blank)form.addEventListener('click',event=>{const button=event.target.closest('button[name="aksi"]');if(!button||button.disabled)return;
  if(button===add){event.preventDefault();const row=document.importNode(blank.content,true).firstElementChild;rows().at(-1).after(row);relabel();field(row,'id').value=crypto.randomUUID();focusRow(row);}
  else if(button.value.startsWith('hapus_baris.')){event.preventDefault();const row=button.closest('[data-goods-row]'),at=Number(row.dataset.rowIndex);row.remove();relabel();focusRow(rows()[Math.min(at,rows().length-1)]);}});
 // Enter in a field never saves; Simpan stays explicit.
 const implicit=form.querySelector('button[type="submit"]');form.addEventListener('submit',event=>{if(event.submitter===implicit)event.preventDefault();});
 form.addEventListener('input',update);update();
 const invalid=form.querySelector('[aria-invalid="true"]');if(invalid){const group=invalid.closest('details');if(group)group.open=true;invalid.focus();}else document.getElementById('document-error')?.focus();
}})();</script>"""
