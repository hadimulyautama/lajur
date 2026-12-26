"""Asset VAT presentation from server snapshots; never calculate tax or post."""
from html import escape
from . import aset_ui_web as ui
from .pembelian_ppn60_web import STYLE as TAX_STYLE

STYLE=TAX_STYLE+'''<style>.asset-tax-confirm input{width:auto;min-height:20px;margin-right:8px}.asset-tax-confirm label{display:flex;align-items:flex-start;gap:8px}.asset-tax-confirm{margin:16px 0}.purchase-workflow [data-asset-tax-fields][hidden],.purchase-workflow [data-asset-tax-confirm][hidden]{display:none!important}</style>'''


def h(value):return escape(str(value),quote=True)


def item_fields(index,row,taxes,*,ready):
    prefix='item.'+str(index)+'.';mode=row.get('mode_pajak')or'tanpa_pajak'
    options=(('tanpa_pajak','Tanpa PPN'),('belum_termasuk','Harga belum termasuk PPN'),('termasuk','Harga sudah termasuk PPN'))
    body='<section class="purchase-tax" data-asset-tax><h3>PPN barang</h3><label>PPN pada harga satuan<select name="'+prefix+'mode_pajak" data-asset-tax-mode>'
    for value,label in options:
        body+='<option value="'+value+'"'+(' selected'if value==mode else'')+(' disabled'if not ready and mode=='tanpa_pajak'and value!='tanpa_pajak'else'')+'>'+label+'</option>'
    body+='</select></label><div class="purchase-tax-fields" data-asset-tax-fields>'
    selected=row.get('pajak_id','');items=list(taxes.get('items',[]))
    if selected and not any(str(x['value'])==str(selected)for x in items):items.append(dict(value=selected,label='Pajak semula — periksa status'))
    picker=ui.lookup(prefix+'pajak_id','Pajak pembelian',items,selected).replace('data-kind="'+prefix+'pajak_id"','data-kind="pajak"').replace(' required','',1)
    if not taxes.get('more'):picker=picker.replace('data-lookup-next>','data-lookup-next disabled>')
    body+=picker+'<label>Pencatatan PPN<select name="'+prefix+'kredit_ppn" data-asset-tax-treatment><option value="">Pilih pencatatan PPN</option>'
    for value,label in(('masukan','PPN Masukan'),('aset','PPN menambah nilai aset')):
        body+='<option value="'+value+'"'+(' selected'if row.get('kredit_ppn')==value else'')+'>'+label+'</option>'
    return body+'</select></label></div><p class="purchase-tax-note">Harga satuan yang diisi tetap mengikuti faktur pemasok. Neto, PPN, nilai aset dan utang dihitung oleh server menurut tanggal faktur.</p>'+(''if ready else'<p>PPN Pembelian Aset belum aktif. Tagihan tanpa PPN tetap tersedia.</p>')+'</section>'


def confirmation(value,*,required=False):
    return '<div class="asset-tax-confirm" data-asset-tax-confirm><label><input type="checkbox" name="konfirmasi_ppn" value="belum_dicatat"'+(' checked'if value=='belum_dicatat'else'')+(' required'if required else'')+'>Jika ada PPN, saya memastikan PPN faktur ini belum dibukukan, termasuk pada DP atau termin sebelumnya.</label></div>'


def has_snapshot(snapshot):return 'item_pajak'in snapshot


def summary(snapshot):
    if not has_snapshot(snapshot):return ''
    # Required snapshot66 amounts deliberately have no gross-as-cost fallback.
    labels=(('total_dasar','Nilai sebelum PPN'),('total_ppn','PPN seluruh barang'),('total_aset','Nilai aset'),('total_ppn_masukan','PPN Masukan'),('jumlah','Utang pemasok'))
    return '<div class="purchase-tax-summary"><h3>Ringkasan Tagihan</h3><dl>'+''.join('<dt>'+label+'</dt><dd>'+ui.money(int(snapshot[key]))+'</dd>'for key,label in labels)+'</dl><p>Kas tidak berubah. Penyusutan belum dimulai.</p></div>'


def item_snapshot(item,account=h):
    label={'tanpa_pajak':'Tanpa PPN','belum_termasuk':'Harga belum termasuk PPN','termasuk':'Harga sudah termasuk PPN'}[item['mode_pajak']]
    if item['mode_pajak']!='tanpa_pajak':label+=' · '+('PPN Masukan'if item['kredit_ppn']=='masukan'else'PPN menambah nilai aset')
    body='<article class="purchase-tax"><h4>'+h(item['nama'])+'</h4><p>'+h(label)+'</p>'
    for key,name in(('nilai_input','Jumlah harga yang diisi'),('nilai_dasar','Neto'),('ppn','PPN'),('bruto','Total Tagihan'),('nilai_aset','Nilai aset')):body+='<span class="purchase-tax-value">'+name+': '+h(ui.money(int(item[key])))+'</span>'
    tax=item.get('data_pajak')
    if tax:
        body+='<p class="purchase-tax-snapshot">Tarif tersimpan '+h(tax.get('tarif','—'))+'% · berlaku mulai '+h(ui.day(tax['mulai'])if tax.get('mulai')else'—')+' · bukti '+h(tax.get('referensi_bukti')or'—')+' · akun PPN '+(account(item['akun_pajak'])if item.get('akun_pajak')else'—')+'</p>'
    return body+'</article>'


def details(snapshot,account=h):
    return summary(snapshot)+''.join(item_snapshot(x,account)for x in snapshot['item_pajak'])if has_snapshot(snapshot)else''


JS=r'''
 function syncAssetTax(clear=false){let taxed=false;for(const row of form.querySelectorAll('[data-asset-tax]')){const mode=row.querySelector('[data-asset-tax-mode]'),fields=row.querySelector('[data-asset-tax-fields]'),enabled=mode.value!=='tanpa_pajak';taxed=taxed||enabled;fields.hidden=!enabled;for(const control of fields.querySelectorAll('select[name]')){if(!enabled&&clear)control.value='';control.required=enabled;}}const box=form.querySelector('[data-asset-tax-confirm]'),check=box?.querySelector('input');if(box){box.hidden=!taxed;check.disabled=!taxed;check.required=taxed;if(!taxed&&clear)check.checked=false;}}
 function appendAssetTaxSummary(s){if(!Object.prototype.hasOwnProperty.call(s,'item_pajak'))return false;const box=text('div','');box.className='purchase-tax-summary';box.append(text('h3','Ringkasan Tagihan'));for(const[key,label]of[['total_dasar','Nilai sebelum PPN'],['total_ppn','PPN seluruh barang'],['total_aset','Nilai aset'],['total_ppn_masukan','PPN Masukan'],['jumlah','Utang pemasok']])box.append(text('p',label+': '+money(s[key])));box.append(text('p','Kas tidak berubah. Penyusutan belum dimulai.'));target.append(box);for(const item of s.item_pajak){const mode=item.mode_pajak==='tanpa_pajak'?'Tanpa PPN':(item.mode_pajak==='termasuk'?'Harga sudah termasuk PPN':'Harga belum termasuk PPN')+' · '+(item.kredit_ppn==='masukan'?'PPN Masukan':'PPN menambah nilai aset');const line=text('p',item.nama+' · '+mode+' · Jumlah harga yang diisi '+money(item.nilai_input)+' · Neto '+money(item.nilai_dasar)+' · PPN '+money(item.ppn)+' · Total Tagihan '+money(item.bruto)+' · Nilai aset '+money(item.nilai_aset));target.append(line);if(item.data_pajak)target.append(text('p','Tarif tersimpan '+item.data_pajak.tarif+'% · Akun PPN '+(item.akun_pajak||'—')+' · Bukti '+(item.data_pajak.referensi_bukti||'—')));}return true;}
'''
