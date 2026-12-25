"""Purchase VAT presentation from stored/server snapshots; no tax calculation or writes."""
import re
from . import pembelian_barang as domain
from .produk_web import text, field, select
from .persediaan_forms import picker
from .saldo_awal_web import item_row as stock_item_row
from .tampilan_rupiah import rupiah,JS as RUPIAH_JS
from .tampilan_tanggal import tanggal_tampil

NOTICE = 'PPN dapat diatur pada setiap barang. Pilih apakah PPN dicatat sebagai Masukan atau menambah nilai persediaan.'
DATE_LIMIT = 'Untuk pembelian ber-PPN, tanggal barang diterima dan tanggal faktur harus sama; jangan mengubah tanggal sebenarnya.'
STYLE = '''<style>
.purchase-tax{margin:14px 0;padding:14px;border:1px solid #b8cbbd;border-radius:10px;min-width:0}.purchase-tax h3{font-size:15px;margin:0 0 8px}.purchase-tax-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.purchase-tax-fields>*{min-width:0}.purchase-tax-fields[hidden]{display:none}.purchase-tax-fields .purchase-tax-note{grid-column:1/-1}.purchase-tax-note{margin:10px 0 0;overflow-wrap:anywhere}.purchase-tax-summary{border-top:1px solid #b8cbbd;margin-top:14px;padding-top:14px}.purchase-tax-summary dl{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px 12px;margin:0}.purchase-tax-summary dd{margin:0;text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.purchase-tax-summary dt{overflow-wrap:anywhere}.purchase-tax-snapshot{display:block;margin-top:5px;white-space:normal;overflow-wrap:anywhere;font-size:13px}.purchase-tax-value{display:block;font-variant-numeric:tabular-nums;white-space:nowrap}.purchase-tax-comparison{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:14px 0}.purchase-tax-comparison section{min-width:0;padding:12px;border:1px solid #b8cbbd;border-radius:9px}.purchase-tax-comparison h3{font-size:14px;margin:0 0 8px}.purchase-tax-comparison p{margin:5px 0}.purchase-tax-comparison strong{display:block;white-space:nowrap;font-variant-numeric:tabular-nums}.purchase-tax-comparison .delta{font-weight:650}
@media(max-width:760px){.purchase-tax-comparison{grid-template-columns:minmax(0,1fr)}.purchase-tax-fields{grid-template-columns:minmax(0,1fr)}.purchase-tax-summary dl{grid-template-columns:minmax(0,1fr)}.purchase-tax-summary dd{text-align:left;margin-bottom:8px}.purchase-tax-summary{font-size:14px}}
</style>'''


def item_row(row,index,goods,taxes=None,*,ppn_ready=False):
    """Keep the existing product/unit/quantity editor, add optional per-item VAT."""
    mode=row.get('mode_pajak') or 'tanpa_pajak'
    options=[('tanpa_pajak','Tanpa PPN'),('belum_termasuk','Nilai belum termasuk PPN'),('termasuk','Nilai sudah termasuk PPN')]
    mode_html=select('mode_pajak','PPN item',options,mode,'data-tax-mode')
    if not ppn_ready and mode=='tanpa_pajak':
        mode_html=mode_html.replace('value="belum_termasuk"','value="belum_termasuk" disabled').replace('value="termasuk"','value="termasuk" disabled')
    catalog=picker('pajak_id','Pajak pembelian','pajak',taxes or {},row.get('pajak_id','')).replace(' required','',1)
    credit=select('kredit_ppn','Pencatatan PPN',[('','Pilih pencatatan PPN'),('masukan','PPN Masukan'),('persediaan','PPN menambah nilai persediaan')],row.get('kredit_ppn',''))
    tax=('<section class="purchase-tax" data-purchase-tax>'+mode_html
        +'<div class="purchase-tax-fields" data-tax-fields'+(' hidden' if mode=='tanpa_pajak' else '')+'>'+catalog+credit
        +'<p class="purchase-tax-note">Isi Referensi / bukti PPN di Detail tambahan. '+DATE_LIMIT+'</p></div>'
        +('' if ppn_ready else '<p class="purchase-tax-note" data-tax-unavailable>PPN Pembelian belum aktif. Pembelian tanpa PPN tetap tersedia.</p>')+'</section>')
    original=stock_item_row(row,index,goods,value_label='Nilai total baris (Rp)')
    original=re.sub(r'<p class="note">Jumlah maksimal enam desimal.*?</p>','<p class="note">Nilai total baris setelah diskon dagang. Angka tanpa pemisah ribuan.</p>',original)
    return original.replace('<button type="button" class="secondary" data-remove>',tax+'<button type="button" class="secondary" data-remove>',1)


def has_tax(snapshot):
    return snapshot.get('kontrak_ppn')==60 or any(i.get('data_pajak') for i in snapshot.get('item',()))


def totals(snapshot):
    items=snapshot.get('item',())
    return dict(persediaan=sum(int(i['nilai']) for i in items),dasar=sum(int(i.get('nilai_dasar',i['nilai'])) for i in items),
        ppn=sum(int(i.get('ppn',0)) for i in items),masukan=sum(int(i.get('ppn',0)) for i in items if i.get('kredit_ppn')=='masukan'),utang=int(snapshot['total']))


def summary(snapshot):
    if not has_tax(snapshot):return ''
    amounts=totals(snapshot)
    names=(('dasar','Nilai sebelum PPN'),('ppn','PPN seluruh item'),('persediaan','Nilai persediaan'),('masukan','PPN Masukan'),('utang','Utang pemasok'))
    return '<div class="purchase-tax-summary"><h3>Ringkasan PPN</h3><dl>'+''.join('<dt>'+label+'</dt><dd>'+rupiah(amounts[key])+'</dd>' for key,label in names)+'</dl></div>'



def correction_summary(before,after):
    """A treatment change may keep AP fixed while moving inventory/VAT amounts."""
    if not(has_tax(before) or has_tax(after)):return ''
    old,new=totals(before),totals(after)
    cards=[]
    for key,label in (('persediaan','Nilai persediaan'),('masukan','PPN Masukan'),('utang','Utang pemasok')):
        delta=new[key]-old[key]
        change=('+' if delta>0 else '')+rupiah(delta)+(' (tidak berubah)' if delta==0 else '')
        cards.append('<section data-correction-metric="'+key+'"><h3>'+label+'</h3><p>Sumber<strong>'+rupiah(old[key])+'</strong></p><p>Pengganti<strong>'+rupiah(new[key])+'</strong></p><p class="delta">Selisih '+change+'</p></section>')
    return '<div class="purchase-tax-comparison" data-purchase-correction aria-label="Perbandingan sumber dan pengganti">'+''.join(cards)+'</div>'


def tax_text(item):
    tax=item.get('data_pajak')
    if not tax:return 'Tanpa PPN'
    treatment='PPN Masukan' if item.get('kredit_ppn')=='masukan' else 'PPN menambah nilai persediaan'
    mode='Nilai termasuk PPN' if item.get('mode_pajak')=='termasuk' else 'Nilai belum termasuk PPN'
    return mode+' · '+treatment+' · tarif tersimpan '+str(tax.get('tarif','—'))+'%'


def item_snapshot(item):
    """Never re-resolve current catalogue or reinterpret original entered value."""
    tax=item.get('data_pajak')
    if not tax:return '<span class="purchase-tax-snapshot">Tanpa PPN</span>'
    rows=[('Nilai diisi',rupiah(item['nilai_input'])),('Neto',rupiah(item['nilai_dasar'])),('PPN',rupiah(item['ppn'])),('Total tagihan',rupiah(item['bruto'])),('Nilai persediaan',rupiah(item['nilai']))]
    figures=''.join('<span class="purchase-tax-value">'+label+': '+text(value)+'</span>' for label,value in rows)
    info=tax_text(item)+' · berlaku mulai '+tanggal_tampil(tax.get('mulai'))+' · bukti '+str(tax.get('referensi_bukti') or '—')
    if item.get('akun_pajak'):info+=' · akun PPN '+str(item['akun_pajak'])
    return figures+'<span class="purchase-tax-snapshot">'+text(info)+'</span>'


JS_HELPERS=RUPIAH_JS+r'''
 function purchaseTaxTotals(s){const item=s.item||[];return{persediaan:item.reduce((n,i)=>n+BigInt(String(i.nilai)),0n),dasar:item.reduce((n,i)=>n+BigInt(String(i.nilai_dasar??i.nilai)),0n),ppn:item.reduce((n,i)=>n+BigInt(String(i.ppn??0)),0n),masukan:item.filter(i=>i.kredit_ppn==='masukan').reduce((n,i)=>n+BigInt(String(i.ppn??0)),0n),utang:BigInt(String(s.total))};}
 function purchaseHasTax(s){return s.kontrak_ppn===60||(s.item||[]).some(i=>i.data_pajak);}
 function appendPurchaseTaxSummary(target,s){if(!purchaseHasTax(s))return;const amounts=purchaseTaxTotals(s),box=node('div',undefined,{class:'purchase-tax-summary'}),dl=node('dl');box.append(node('h3','Ringkasan PPN'));for(const[key,label]of[['dasar','Nilai sebelum PPN'],['ppn','PPN seluruh item'],['persediaan','Nilai persediaan'],['masukan','PPN Masukan'],['utang','Utang pemasok']])dl.append(node('dt',label),node('dd',rupiah(amounts[key])));box.append(dl);target.append(box);}
 function appendPurchaseCorrection(target,before,after){if(!purchaseHasTax(before)&&!purchaseHasTax(after))return false;const old=purchaseTaxTotals(before),next=purchaseTaxTotals(after),box=node('div',undefined,{class:'purchase-tax-comparison','data-purchase-correction':'1','aria-label':'Perbandingan sumber dan pengganti'});for(const[key,label]of[['persediaan','Nilai persediaan'],['masukan','PPN Masukan'],['utang','Utang pemasok']]){const delta=next[key]-old[key],card=node('section',undefined,{'data-correction-metric':key});card.append(node('h3',label));for(const[label,value]of[['Sumber',old[key]],['Pengganti',next[key]]]){const p=node('p',label);p.append(node('strong',rupiah(value)));card.append(p);}card.append(node('p','Selisih '+(delta>0n?'+':'')+rupiah(delta)+(delta===0n?' (tidak berubah)':''),{class:'delta'}));box.append(card);}target.append(box);return true;}
 function purchaseTaxDescription(i){if(!i.data_pajak)return'Tanpa PPN';return(i.mode_pajak==='termasuk'?'Nilai termasuk PPN':'Nilai belum termasuk PPN')+' · '+(i.kredit_ppn==='masukan'?'PPN Masukan':'PPN menambah nilai persediaan')+' · Neto '+rupiah(i.nilai_dasar)+' · PPN '+rupiah(i.ppn)+' · Tagihan '+rupiah(i.bruto)+' · Nilai persediaan '+rupiah(i.nilai);}
 function syncPurchaseTax(row,clear=false){const mode=row.querySelector('[data-tax-mode]'),fields=row.querySelector('[data-tax-fields]');if(!mode||!fields)return;const enabled=mode.value!=='tanpa_pajak';fields.hidden=!enabled;if(!enabled&&clear)for(const control of fields.querySelectorAll('select[name]'))control.value='';for(const control of fields.querySelectorAll('select[name]'))control.required=enabled;}
'''
