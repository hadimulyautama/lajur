"""Server-derived goods invoice impact, on the shared form engine."""
from .persediaan_form_client import script
from .penjualan_barang import SOURCE_ROUTES
import json
SCRIPT=script(' const sourceRoutes='+json.dumps(SOURCE_ROUTES,separators=(',',':'))+';\n'+r'''
 const priceMinor=value=>{const[w,f='']=String(value).split('.');return BigInt(w)*100n+BigInt(f.padEnd(2,'0'));};
 const priceInput=form.querySelector('[data-row] input[name=harga]'),unitSelect=form.querySelector('select[name=satuan]');
 // Recovery has disabled visible controls plus enabled hidden transport fields.
 // namedItem would return a RadioNodeList; bind the actual visible elements.
 const unitLabel=()=>{const label=priceInput?.parentElement;if(label?.firstChild?.nodeType===Node.TEXT_NODE)label.firstChild.textContent='Harga jual per satuan (Rp'+(unitSelect?.value?'/'+unitSelect.value:'')+')';};
 unitSelect?.addEventListener('change',unitLabel);
 function render(data){
  const s=data.snapshot,i=s.item[0];impact.dataset.state='ready';
  impact.replaceChildren(node('h2','Dampak penjualan'),node('p','Piutang bertambah '+money(s.total)+'. HPP '+money(s.total_hpp)+'. Kas/bank tidak berubah.',{class:'impact-total'}));
  impact.append(node('p',i.sku+' · '+i.nama+': '+quantity(i.jumlah)+' '+i.satuan+' × '+money(priceMinor(i.harga))+' per '+i.satuan+' = '+money(i.nilai)+'.'));
  impact.append(node('p','Stok '+s.gudang.kode+': '+quantity(i.saldo.jumlah)+' → '+quantity(i.sesudah_jumlah)+' '+i.dasar+'. Nilai stok '+money(i.saldo.nilai)+' → '+money(i.sesudah_nilai)+'.'));
  impact.append(node('p','Metode biaya: '+(s.metode==='FIFO'?'FIFO':'Rata-rata bergerak')+'. Akun piutang '+s.akun_piutang+' · '+s.nama_piutang+'.'));
  const details=node('details'),summary=node('summary','Dasar HPP dari stok yang dipakai');details.append(summary);
  for(const c of i.sumber||[]){const origin=c.asal||{},base=sourceRoutes[origin.modul],valid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(origin.dokumen_asal||''),url=base&&(origin.modul==='peralihan'?base:valid?base+'/'+origin.dokumen_asal:null),p=node('p');if(url)p.append(node('a',c.label,{href:url}));else p.append(document.createTextNode(c.label));p.append(document.createTextNode(': '+quantity(c.jumlah)+' '+i.dasar+' · '+money(c.nilai)));details.append(p);} 
  impact.append(details);
  const wrap=node('div',undefined,{class:'table-wrap',tabindex:'0'}),table=node('table'),caption=node('caption','Jurnal yang akan dicatat'),head=node('thead'),hr=node('tr');
  for(const label of ['Akun','Debit','Kredit'])hr.append(node('th',label,{scope:'col'}));head.append(hr);const body=node('tbody');
  for(const j of s.jurnal){const r=node('tr');r.append(node('td',j.akun+' · '+j.nama),node('td',money(j.debit)),node('td',money(j.kredit)));body.append(r);}
  table.append(caption,head,body);wrap.append(table);impact.append(wrap);
 }
 initializeStockForm({recoveryAtTop:true,lookupURL:'/penjualan/barang/pilihan',statusURL:key=>'/penjualan/barang/status/'+encodeURIComponent(key),message:'Lengkapi informasi dan barang untuk melihat stok, piutang dan HPP sebelum Simpan.',render,
  isReady:()=>['gudang','pelanggan','tanggal','jatuh_tempo','akun_piutang','produk','satuan','jumlah','harga','pendapatan'].every(n=>form.elements.namedItem(n)?.value.trim()),
  onInvalidate:()=>{impact.dataset.state='pending';},onFailure:()=>{impact.dataset.state='error';},
  onPick:(picker,data)=>{if(picker.dataset.kind!=='barang')return;const unit=unitSelect;if(!unit)return;unit.replaceChildren(new Option('Pilih satuan',''),...(data?.units||[]).map(u=>new Option(u.label,u.code,false,u.code===data.base)));unitLabel();}
 });
''')
