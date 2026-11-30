"""Module-specific presentation; the shared engine owns async/submit/recovery."""
from .persediaan_form_client import script
SCRIPT=script(r'''
 const deleting=form.dataset.deleting==='1',correcting=form.dataset.correcting==='1';
 const q=n=>{const raw=String(n);return quantity(raw.includes('.')?raw.replace(/0+$/,'').replace(/\.$/,''):raw);};
 const input=form.querySelector('[data-quantity-input]'),amountArea=form.querySelector('[data-quantity-area]'),balance=form.querySelector('[data-source-balance]'),quantityError=form.querySelector('[data-quantity-error]');
 const selectedMode=()=>form.querySelector('input[name="mode"]:checked')?.value||'seluruh';
 const unitLabel=unit=>{for(const el of form.querySelectorAll('[data-base-unit]'))el.textContent=unit||'satuan dasar barang';};
 function showBalance(data){if(data&&balance){unitLabel(data.dasar);balance.textContent=(correcting?'Saldo sebelum transfer lama untuk pengganti: ':'Saldo gudang asal pada tanggal transfer: ')+q(data.jumlah)+' '+data.dasar+' / '+money(data.nilai);}}
 function invalidateAmount(){if(balance)balance.textContent='Saldo asal diperbarui bersama dampak. Lengkapi pilihan dan jumlah.';input?.removeAttribute('aria-invalid');if(quantityError)quantityError.textContent='';}
 function modeChanged(clear){if(!input||!amountArea)return;if(clear&&selectedMode()==='seluruh')input.value='';amountArea.hidden=selectedMode()==='seluruh'&&input.value==='';}
 function render(data){
  const s=data.snapshot,r=correcting?s.pengganti:s,u=r.produk.dasar;showBalance(data.available_balance);unitLabel(u);
  impact.replaceChildren(node('h2',correcting?'Dampak koreksi':deleting?'Dampak penghapusan':'Dampak transfer'));impact.append(node('p',r.produk.sku+' · '+r.produk.nama));
  if(correcting)impact.append(node('p','Tercatat: '+q(s.inverse.jumlah)+' '+u+' / '+money(s.inverse.nilai)+' → koreksi: '+q(r.jumlah)+' '+u+' / '+money(r.nilai),{class:'impact-total'}),node('p','Pembalik dan pengganti disimpan bersama; sumber tetap dalam riwayat.'));
  else{
   const label=deleting?'Dikembalikan sesuai transfer asal: ':r.mode==='sebagian'?(/^0(?:\.0+)?$/.test(String(r.sesudah_asal_jumlah))?'Dipindahkan · Seluruh saldo (sesuai jumlah yang diisi): ':'Dipindahkan · Sebagian: '):'Dipindahkan · Seluruh saldo: ';
   impact.append(node('p',label+q(r.jumlah)+' '+u+' / '+money(r.nilai),{class:'impact-total'}));
  }
  const rule={'FIFO_SUMBER_ASAL_REMAINING_HALF_UP_SEN_1':'FIFO · sumber finansial asal','AVERAGE_GUDANG_REMAINING_HALF_UP_SEN_1':'Rata-rata bergerak · barang–gudang','PROPORSI_SALDO_HALF_UP_SEN_1':'Proporsi saldo gudang','INVERSE_NILAI_ASLI':'Nilai dan alokasi asli yang dibalik'}[r.aturan_alokasi]||'Sesuai dokumen asal';impact.append(node('p','Dasar biaya: '+rule+'.'));
  if(BigInt(String(r.nilai))===0n)impact.append(node('p','Nilai tercatat yang ikut Rp0; jumlah tetap berpindah.'));
  const grid=node('div',undefined,{class:'transfer-balances'}),before=correcting?[s.inverse.saldo_asal,s.inverse.saldo_tujuan]:[r.saldo_asal,r.saldo_tujuan];
  for(const[index,label,g,aq,av]of [[0,'Asal',r.gudang_asal,r.sesudah_asal_jumlah,r.sesudah_asal_nilai],[1,'Tujuan',r.gudang_tujuan,r.sesudah_tujuan_jumlah,r.sesudah_tujuan_nilai]]){
   const b=before[index],card=node('section');card.append(node('h3',label+' · '+g.kode+' · '+g.nama),node('p',correcting?'Saldo aktual → setelah koreksi':'Awal → '+(index===0&&!deleting?'sisa':'sesudah')),node('p','Jumlah: '+q(b.jumlah)+' → '+q(aq)+' '+u),node('p','Nilai: '+money(b.nilai)+' → '+money(av)));grid.append(card);
  }
  impact.append(grid,node('p','Total barang ini di seluruh gudang perusahaan tetap: '+q(r.total_perusahaan.jumlah)+' '+u+' / '+money(r.total_perusahaan.nilai)),node('p','Akun aset: '+r.produk.akun_persediaan+' · '+r.produk.nama_aset),node('p','Tidak membuat jurnal baru atau HPP.'));
  if(deleting)impact.append(node('p','Ini menghapus salah catat pada tanggal asal, bukan mencatat pemindahan fisik kembali sekarang.'));
  if(data.controls?.length){const details=node('details');details.append(node('summary','Rekonsiliasi akun persediaan sebelum Simpan'));for(const c of data.controls)details.append(node('p',c.code+' · '+c.name+': stok '+money(c.stock)+'; GL '+money(c.gl)+'; selisih GL−stok '+money(c.difference)));details.append(node('p','Transfer tidak menghapus selisih rekonsiliasi yang sudah ada.'));impact.append(details);}
 }
 const engine=initializeStockForm({statusURL:key=>'/persediaan/transfer/status/'+encodeURIComponent(key),lookupURL:'/persediaan/transfer/pilihan',message:correcting?'Pilih mode dan jumlah koreksi untuk menghitung dampak.':'Lengkapi gudang asal, tujuan, barang dan tanggal untuk menghitung dampak.',render,autoStart:!deleting,
  onInvalidate:invalidateAmount,onPick:(picker,data)=>{if(picker.dataset.kind==='barang')unitLabel(data?.base);},
  onFailure:data=>{showBalance(data.available_balance);const bad=selectedMode()==='sebagian'&&input?.value.trim()&&typeof data.error==='string'&&data.error.startsWith('Jumlah');if(input&&bad)input.setAttribute('aria-invalid','true');if(quantityError&&bad)quantityError.textContent=data.error;},
  isReady:()=>correcting?!!form.elements.namedItem('sumber')?.value:['gudang_asal','gudang_tujuan','produk','tanggal'].every(k=>!!form.elements.namedItem(k)?.value)});
 if(!engine||engine.uncertain)return;
 modeChanged(false);for(const radio of form.querySelectorAll('input[name="mode"]'))radio.addEventListener('change',()=>{modeChanged(true);engine.schedule();});
 const details=form.closest('details[data-delete-transfer]');if(details)details.addEventListener('toggle',()=>{if(details.open)engine.preview();});
 form.querySelector('[data-cancel-delete]')?.addEventListener('click',event=>{if(details){event.preventDefault();details.open=false;details.querySelector('summary')?.focus({preventScroll:true});}});
''')
