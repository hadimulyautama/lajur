"""Transfer-specific presentation; shared controller owns async and submit state."""
from .persediaan_form_client import script
SCRIPT=script(r'''
 const deleting=form.dataset.deleting==='1';
 const q=n=>{const raw=String(n);return quantity(raw.includes('.')?raw.replace(/0+$/,'').replace(/\.$/,''):raw);};
 function render(data){
  const s=data.snapshot,u=s.produk.dasar;impact.replaceChildren(node('h2',deleting?'Dampak penghapusan':'Dampak transfer'));
  impact.append(node('p',s.produk.sku+' · '+s.produk.nama),node('p',(deleting?'Dikembalikan sesuai transfer asal: ':'Dipindahkan seluruhnya: ')+q(s.jumlah)+' '+u+' / '+money(s.nilai),{class:'impact-total'}));
  const grid=node('div',undefined,{class:'transfer-balances'});
  for(const [label,g,b,aq,av] of [['Asal',s.gudang_asal,s.saldo_asal,s.sesudah_asal_jumlah,s.sesudah_asal_nilai],['Tujuan',s.gudang_tujuan,s.saldo_tujuan,s.sesudah_tujuan_jumlah,s.sesudah_tujuan_nilai]]){
   const card=node('section');card.append(node('h3',label+' · '+g.kode+' · '+g.nama),node('p','Jumlah: '+q(b.jumlah)+' → '+q(aq)+' '+u),node('p','Nilai: '+money(b.nilai)+' → '+money(av)));grid.append(card);
  }
  impact.append(grid,node('p','Total barang ini di seluruh gudang perusahaan tetap: '+q(s.total_perusahaan.jumlah)+' '+u+' / '+money(s.total_perusahaan.nilai)),
   node('p','Akun aset: '+s.produk.akun_persediaan+' · '+s.produk.nama_aset),node('p','Tidak membuat jurnal baru atau HPP.'));
  if(deleting)impact.append(node('p','Ini menghapus salah catat pada tanggal asal, bukan mencatat pemindahan fisik kembali sekarang.'));
  if(data.controls?.length){const details=node('details'),summary=node('summary','Rekonsiliasi akun persediaan sebelum Simpan');details.append(summary);
   for(const c of data.controls)details.append(node('p',c.code+' · '+c.name+': stok '+money(c.stock)+'; GL '+money(c.gl)+'; selisih GL−stok '+money(c.difference)));
   details.append(node('p','Transfer tidak menghapus selisih rekonsiliasi yang sudah ada.'));impact.append(details);}
 }
 const engine=initializeStockForm({statusURL:key=>'/persediaan/transfer/status/'+encodeURIComponent(key),lookupURL:'/persediaan/transfer/pilihan',message:'Lengkapi gudang asal, tujuan, barang dan tanggal untuk menghitung dampak.',render,autoStart:!deleting,
  isReady:()=>['gudang_asal','gudang_tujuan','produk','tanggal'].every(k=>!!form.elements.namedItem(k)?.value)});
 if(!engine||engine.uncertain)return;
 const details=form.closest('details[data-delete-transfer]');
 if(details)details.addEventListener('toggle',()=>{if(details.open)engine.preview();});
 form.querySelector('[data-cancel-delete]')?.addEventListener('click',event=>{if(details){event.preventDefault();details.open=false;details.querySelector('summary')?.focus({preventScroll:true});}});
''')
