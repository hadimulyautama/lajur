"""Purchase-specific row and impact hooks on the shared inventory form controller."""
from .persediaan_form_client import script
from .pembelian_ppn60_web import JS_HELPERS
SCRIPT=script(JS_HELPERS+r'''
 function updateRows(){const rows=[...area.querySelectorAll('[data-row]')];rows.forEach((r,i)=>{r.querySelector('legend').textContent='Barang '+(i+1);const b=r.querySelector('[data-remove]');if(b)b.disabled=rows.length===1;});const b=form.querySelector('[data-add]');if(b)b.disabled=rows.length>=20;}
 function render(data){
  const root=data.snapshot,correcting=form.dataset.mode==='ubah',deleting=form.dataset.mode==='hapus',s=correcting?root.pengganti:root;
  impact.replaceChildren(node('h2',deleting?'Dampak penghapusan':correcting?'Dampak koreksi':'Dampak pembelian'));
  if(correcting){if(!appendPurchaseCorrection(impact,root.inverse,s))impact.append(node('p','Utang sumber '+rupiah(root.inverse.total)+' → pengganti '+rupiah(s.total)+'. Selisih '+rupiah(BigInt(String(s.total))-BigInt(String(root.inverse.total)))+'. Pembalik dan pengganti dicatat bersama.',{class:'impact-total'}));}
  else impact.append(node('p',(deleting?'Mengurangi':'Menambah')+' nilai persediaan '+rupiah(purchaseTaxTotals(s).persediaan)+' dan utang '+rupiah(s.total)+'. Kas/bank tidak berubah.',{class:'impact-total'}));
  const old=correcting?root.inverse.item:[];
  for(const i of s.item){const original=old.find(x=>x.produk===i.produk);const q=correcting&&original?original.saldo.jumlah:i.saldo.jumlah,v=correcting&&original?original.saldo.nilai:i.saldo.nilai;
   impact.append(node('p',i.sku+' · '+i.nama+': '+quantity(q)+' → '+quantity(i.sesudah_jumlah)+' '+i.dasar+'; nilai '+rupiah(v)+' → '+rupiah(i.sesudah_nilai)));if(i.data_pajak)impact.append(node('p',purchaseTaxDescription(i),{class:'purchase-tax-snapshot'}));
  }
  for(const i of old.filter(x=>!s.item.some(y=>y.produk===x.produk)))impact.append(node('p',i.sku+' · '+i.nama+' (dihapus dari pengganti): '+quantity(i.saldo.jumlah)+' → '+quantity(i.sesudah_jumlah)+' '+i.dasar+'; nilai '+rupiah(i.saldo.nilai)+' → '+rupiah(i.sesudah_nilai)));
  for(const [index,item]of s.item.entries()){if(item.data_pajak){const select=area?.querySelectorAll('select[name=pajak_id]')[index],option=select?.selectedOptions[0];if(option&&select.value===item.data_pajak.pajak_id)option.textContent=item.data_pajak.nama+' '+String(item.data_pajak.tarif).replace('.',',')+'%';}}
  appendPurchaseTaxSummary(impact,s);impact.append(node('p','Akun utang: '+s.akun_utang.kode+' · '+s.akun_utang.nama),node('p','Tidak mencatat pembayaran, HPP atau pendapatan.'));
  if(data.before)impact.append(node('p','Jurnal asal tetap tercatat. Koreksi/Hapus memakai pembalik pada tanggal asal.'));
 }
 const engine=initializeStockForm({statusURL:key=>'/pembelian/tagihan/status/'+encodeURIComponent(key),lookupURL:'/pembelian/tagihan/pilihan',message:'Lengkapi informasi dan item untuk menghitung dampak.',render,
  lookupParams:(params,picker)=>{if(picker.dataset.kind==='pajak')params.set('tanggal',form.elements.namedItem('tanggal_faktur')?.value||'');},
  onPick:(picker,data)=>{const row=picker.closest('[data-row]');if(!row||!data?.units)return;const unit=row.querySelector('select[name=satuan]');if(unit)unit.replaceChildren(...data.units.map(u=>new Option(u.label,u.code,false,u.code===data.base)));}
 });
 if(!engine||engine.uncertain)return;
 const {schedule,setupPicker}=engine;
 // A required field must never stay unseen inside a closed section.
 const extra=form.querySelector('[data-extra]');
 if(extra)form.addEventListener('invalid',event=>{if(extra.contains(event.target))extra.open=true;},true);
 form.querySelector('[data-add]')?.addEventListener('click',()=>{if(area.querySelectorAll('[data-row]').length>=20)return;area.append(form.querySelector('template[data-item-template]').content.cloneNode(true));const row=area.lastElementChild;row.querySelectorAll('[data-picker]').forEach(setupPicker);syncPurchaseTax(row);updateRows();row.querySelector('select')?.focus();schedule();});
 area?.addEventListener('click',event=>{if(!event.target.matches('[data-remove]')||area.querySelectorAll('[data-row]').length<=1)return;const row=event.target.closest('[data-row]'),focus=row.previousElementSibling?.querySelector('select')||form.querySelector('[data-add]');row.remove();updateRows();focus?.focus();schedule();});
 if(area){area.querySelectorAll('[data-row]').forEach(syncPurchaseTax);area.addEventListener('change',event=>{if(event.target.matches('[data-tax-mode]')){syncPurchaseTax(event.target.closest('[data-row]'),true);if(extra&&event.target.value!=='tanpa_pajak')extra.open=true;schedule();}else if(['kredit_ppn'].includes(event.target.name))schedule();});updateRows();}
''')
