"""Conversion lifecycle UI: document changes and current stock effects stay distinct."""
from decimal import Decimal
from . import konversi_produk as domain,konversi_tampilan as base
from .produk_web import text
from .persediaan_forms import json_data,cancel_control
from .persediaan_form_client import script
from .tampilan_tanggal import tanggal_tampil,waktu_tampil
BASE=domain.BASE
STYLE='<style>.conversion-actions{display:flex;gap:.6rem;flex-wrap:wrap;margin:1rem 0}.conversion-actions .danger{color:#9f2020;border-color:#bd4b4b}.conversion button.secondary{background:#edf1ee;color:#173e2c;border:1px solid #8da397}.conversion button.danger{background:#9f2020;color:#fff;border:1px solid #9f2020}.conversion-diff{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,18rem),1fr));gap:.75rem}.conversion-diff article{border:1px solid #dbe2e8;border-radius:.6rem;padding:.8rem;min-width:0;overflow-wrap:anywhere}.conversion-diff dl{margin:.5rem 0}.conversion-diff dt{font-weight:600}.conversion-diff dd{margin:0 0 .4rem}.conversion-state{font-weight:650}.conversion-audit{border-top:1px solid #dbe2e8;margin-top:1.5rem;padding-top:1rem}</style>'

def actions(row,state,*,writable=False):
    result=STYLE+'<p class="conversion-state">Status: '+text(state['status'])+'</p>'
    if state['parent']:
        parent=state['parent'];label=('Menggantikan '+parent[4]) if len(parent)>4 else 'Konversi pengganti — lihat versi sebelumnya'
        result+='<p class="notice"><a href="'+BASE+'/'+str(parent[1])+'">'+text(label)+'</a>. Perbaikan transaksi yang sama, bukan proses produksi baru.</p>'
    if state['op']:
        op=state['op'];result+='<p>Konversi ini sudah '+('dikoreksi' if op[1]=='ubah' else 'dihapus')+'. Riwayat asli tetap tersedia.</p>'
        if op[2]:result+='<p><a href="'+BASE+'/'+str(op[2])+'">Buka konversi pengganti</a></p>'
    elif state['reason']:result+='<p role="status">'+text(state['reason'])+'</p>'
    elif not writable:result+='<p role="status">Ubah/Hapus Konversi sedang dijeda.</p>'
    else:
        result+='<div class="conversion-actions">'
        if not state['edit_reason']:result+='<a class="action secondary" href="'+BASE+'/'+str(row['id'])+'/ubah">Ubah Konversi</a>'
        result+='<a class="action secondary danger" href="'+BASE+'/'+str(row['id'])+'/hapus">Hapus</a></div>'
        if state['edit_reason']:result+='<p role="status">'+text(state['edit_reason'])+'</p>'
    return result

def history(row,state):
    parent=state['parent'];op=state['op']
    if not parent and not op:return ''
    body='<section class="conversion-audit"><h3>Riwayat perubahan</h3>'
    if parent:body+='<p>Pengganti dari <a href="'+BASE+'/'+str(parent[1])+'">konversi sebelumnya</a> · '+text(waktu_tampil(parent[3]))+'.</p>'
    if op:
        body+='<p>'+('Diubah' if op[1]=='ubah' else 'Dihapus')+' · '+text(waktu_tampil(op[4]))+'. Efektif '+text(tanggal_tampil(row['tanggal']))+'.</p>'
        if op[3]:body+='<p><a href="/jurnal/'+str(op[3])+'">Jurnal pembalik</a></p>'
        else:body+='<p>Nilai bersih jurnal asal nol; pembalikan hanya stok/sumber biaya.</p>'
        if op[2]:body+='<p><a href="'+BASE+'/'+str(op[2])+'">Konversi dan jurnal pengganti</a></p>'
    return body+'</section>'

def entries(snapshot):
    result={}
    for kind,rows in [('Bahan',snapshot.get('bahan',[])),('Hasil',snapshot.get('semua_hasil',[snapshot['hasil']]))]:
        for r in rows:result[(kind,r['produk'])]=dict(label=kind+' · '+r['sku']+' · '+r['nama'],qty=Decimal(r['jumlah_dasar']),unit=r['dasar'],value=int(r['nilai']))
    for r in snapshot['biaya']:
        key=('Biaya',r['akun']);prior=result.get(key,dict(label='Biaya proses · '+r['akun']+' · '+r['nama'],qty=None,unit='',value=0));prior['value']+=int(r['nilai']);result[key]=prior
    return result

def stock_effects(operation):
    new=operation.get('pengganti');deltas={}
    if new:
        for sign,rows in [(-1,new['bahan']),(1,new.get('semua_hasil',[new['hasil']]))]:
            for row in rows:
                q,v=deltas.get(row['produk'],(Decimal(0),0));deltas[row['produk']]=(q+sign*Decimal(row['jumlah_dasar']),v+sign*int(row['nilai']))
    return [dict(row,akhir_jumlah=format(Decimal(row['sesudah_jumlah'])+deltas.get(row['produk'],(Decimal(0),0))[0],'f'),akhir_nilai=int(row['sesudah_nilai'])+deltas.get(row['produk'],(Decimal(0),0))[1]) for row in operation['dampak_hapus']]

def comparison(operation):
    if not operation:return '<h3>Perubahan dan dampak saldo</h3><p>Sesuaikan isian untuk melihat perbandingan terbaru sebelum Simpan.</p>'
    deleting=operation['jenis']=='hapus';old=entries(operation['sumber']);new={} if deleting else entries(operation['pengganti'])
    body='<h3>Perubahan dokumen</h3><p>'+('Pengaruh konversi ini pada stok dan jurnal akan dibatalkan. Riwayat tetap tersedia.' if deleting else 'Asal dibanding koreksi yang akan disimpan. Biaya mengikuti sumber bahan aktual dan metode perusahaan.')+'</p><div class="conversion-diff">'
    for key in dict.fromkeys([*old,*new]):
        a,b=old.get(key),new.get(key);meta=a or b
        def value(row):
            if not row:return 'Tidak ada · '+domain.money(0)
            return (text(domain.text_number(row['qty']))+' '+text(row['unit'])+' · ' if row['qty'] is not None else '')+domain.money(row['value'])
        delta=(b['value'] if b else 0)-(a['value'] if a else 0)
        body+='<article><h4>'+text(meta['label'])+'</h4><dl><dt>Asal</dt><dd>'+value(a)+'</dd><dt>'+('Setelah Hapus' if deleting else 'Koreksi')+'</dt><dd>'+value(b)+'</dd><dt>Selisih nilai dokumen</dt><dd>'+domain.money(delta)+'</dd></dl></article>'
    body+='</div><h3>Dampak saldo gudang saat ini</h3><p>Efektif '+text(tanggal_tampil(operation['tanggal']))+'. Kas, utang dan pendapatan tidak berubah.</p><div class="conversion-diff">'
    for row in stock_effects(operation):body+='<article><h4>'+text(row['sku'])+' · '+text(row['nama'])+'</h4><dl><dt>Sekarang</dt><dd>'+text(domain.text_number(row['sebelum_jumlah']))+' '+text(row['dasar'])+' · '+domain.money(row['sebelum_nilai'])+'</dd><dt>Setelah '+('Hapus' if deleting else 'Ubah')+'</dt><dd>'+text(domain.text_number(row['akhir_jumlah']))+' '+text(row['dasar'])+' · '+domain.money(row['akhir_nilai'])+'</dd></dl></article>'
    body+='</div>'
    if not deleting:body+='<p>Referensi: '+text(operation['sumber'].get('referensi') or '—')+' → '+text(operation['input']['referensi'] or '—')+'.</p>'
    return body

# Uses the same submit/replay/stale-response engine as inventory forms. No GET writes.
DELETE_SCRIPT=script(r'''initializeStockForm({isReady:()=>true,recoveryAtTop:true,statusURL:key=>'/manufaktur/konversi/aksi/status/'+encodeURIComponent(key),message:'Memeriksa dampak Hapus…',render:data=>{impact.replaceChildren();window.lajurRenderConversionCorrection(impact,data.correction);}});''')

def deletion(ident,values,row,*,snapshot=None,error='',loading=False,writable=False,uncertain=False):
    hidden=base.hidden(values,(*domain.FIELDS,'kontrak','dasar_alokasi','sumber','jenis','label_produk','label_gudang'))
    hidden+=''.join('<input type="hidden" name="'+prefix+'_'+key+'" value="'+text(r.get(key,''))+'">' for prefix,keys in domain.ALL_ROW_FIELDS.items() for r in values.get(prefix,[]) for key in keys)
    heading='<h2>Hapus Konversi '+text(row['nomor'])+'?</h2><p>Tanggal efektif '+text(values['tanggal'])+' · '+text(values['label_gudang'])+'.</p><p>Bahan dikembalikan ke saldo catatan, hasil dikeluarkan dan pengaruh biaya/jurnal dibatalkan. Ini pembetulan catatan, bukan perpindahan fisik.</p>'
    disabled=loading or uncertain
    recover=''
    if uncertain:recover='<div class="recovery-summary"><p role="status">Hasil Hapus belum dapat dipastikan. Jangan membuat permintaan lain.</p><a target="_blank" rel="noopener" href="'+BASE+'/aksi/status/'+text(values['permintaan'])+'">Periksa hasil (tab baru)</a><button type="submit" data-retry>Coba isian yang sama</button></div>'
    form='<form method="post" action="'+BASE+'/aksi/'+str(ident)+'/simpan" data-loading="'+('1' if loading else '0')+'" data-uncertain="'+('1' if uncertain else '0')+'" data-writable="'+('1' if writable else '0')+'">'+hidden+recover+'<fieldset'+(' disabled' if disabled else '')+'><section class="impact" data-impact aria-live="polite">'+comparison(snapshot)+'</section><div class="actions"><button type="submit" name="aksi" value="hitung" class="secondary" data-preview formnovalidate>Periksa dampak</button><button type="submit" class="danger" data-save'+('' if writable and values.get('fingerprint') and not disabled else ' disabled')+'>Hapus Konversi</button>'+cancel_control(BASE+'/'+str(row['id']),uncertain=uncertain,deleting=True)+'</div></fieldset></form>'
    return base.STYLE+STYLE+'<div class="inventory conversion"><section class="panel">'+base.alert(error)+heading+CLIENT+form+DELETE_SCRIPT+'</section></div>'

def comparison_data(operation):
    deleting=operation['jenis']=='hapus';old=entries(operation['sumber']);new={} if deleting else entries(operation['pengganti'])
    cards=[]
    def show(row):
        if not row:return 'Tidak ada · '+domain.money(0)
        return (domain.text_number(row['qty'])+' '+row['unit']+' · ' if row['qty'] is not None else '')+domain.money(row['value'])
    for key in dict.fromkeys([*old,*new]):
        a,b=old.get(key),new.get(key);meta=a or b
        cards.append(dict(label=meta['label'],asal=show(a),koreksi=show(b),selisih=domain.money((b['value'] if b else 0)-(a['value'] if a else 0))))
    balances=[dict(label=r['sku']+' · '+r['nama'],sekarang=domain.text_number(r['sebelum_jumlah'])+' '+r['dasar']+' · '+domain.money(r['sebelum_nilai']),sesudah=domain.text_number(r['akhir_jumlah'])+' '+r['dasar']+' · '+domain.money(r['akhir_nilai'])) for r in stock_effects(operation)]
    return dict(hapus=deleting,tanggal=tanggal_tampil(operation['tanggal']),cards=cards,balances=balances)

CLIENT=r'''<script>window.lajurRenderConversionCorrection=(target,data)=>{
 const n=(tag,text,attrs={})=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;for(const[k,v]of Object.entries(attrs))e.setAttribute(k,v);return e;};
 target.append(n('h3','Perubahan dokumen'),n('p',data.hapus?'Pengaruh konversi ini pada stok dan jurnal akan dibatalkan. Riwayat tetap tersedia.':'Asal dibanding koreksi yang akan disimpan. Biaya mengikuti sumber bahan aktual dan metode perusahaan.'));
 const cards=n('div',undefined,{class:'conversion-diff'});
 for(const r of data.cards){const card=n('article'),dl=n('dl');card.append(n('h4',r.label));for(const[label,value]of [['Asal',r.asal],[data.hapus?'Setelah Hapus':'Koreksi',r.koreksi],['Selisih nilai dokumen',r.selisih]])dl.append(n('dt',label),n('dd',value));card.append(dl);cards.append(card);}target.append(cards,n('h3','Dampak saldo gudang saat ini'),n('p','Efektif '+data.tanggal+'. Kas, utang dan pendapatan tidak berubah.'));
 const balances=n('div',undefined,{class:'conversion-diff'});for(const r of data.balances){const card=n('article'),dl=n('dl');card.append(n('h4',r.label));for(const[label,value]of [['Sekarang',r.sekarang],[data.hapus?'Setelah Hapus':'Setelah Ubah',r.sesudah]])dl.append(n('dt',label),n('dd',value));card.append(dl);balances.append(card);}target.append(balances);
};</script>''' 
