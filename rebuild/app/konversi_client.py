"""Conversion/policy hooks; shared engine owns stale responses and Save transport."""
from .persediaan_form_client import script
SCRIPT=script(r'''
 const policy=form.dataset.kind==='policy';
 const basis=form.querySelector('[data-cost-basis]'),mainCost=form.querySelector('[data-main-cost]');
 function showBasis(s){
  if(basis){basis.replaceChildren(node('h2','Dasar biaya bahan aktual'),node('p','Bahan '+money(s.total_bahan)+' + biaya produksi aktual '+money(s.total_biaya)+' = biaya tersedia '+money(s.total_hasil)+'.'));
   const details=node('details');details.append(node('summary','Lihat sumber biaya bahan'));
   for(const b of s.bahan||[])for(const r of b.sumber||[])details.append(node('p',b.sku+' · '+(r.label||r.id||'Sumber biaya')+': '+quantity(r.jumlah)+' · '+money(r.nilai)));basis.append(details);
  }
  if(mainCost)mainCost.textContent=s.partial?'Belum dialokasikan':money(s.hasil.nilai);
 }
 function renderPartial(data){const s=data.snapshot;showBasis(s);impact.replaceChildren(node('h2','Alokasi hasil belum lengkap'),node('p',s.allocation_error||'Lengkapi hasil samping dan dasar alokasinya.'),node('p','Simpan belum tersedia; stok dan jurnal belum berubah.'));}

 const methodName=m=>({FIFO:'FIFO',AVERAGE:'Rata-rata bergerak'}[m]||m);
 function render(data){
  const s=data.snapshot;if(!policy)showBasis(s);
  const root=form.querySelector('[data-impact]');root.replaceChildren(node('h2',policy?'Dampak aktivasi metode biaya':'Dampak konversi'));
  let impact=root;
  if(data.correction&&window.lajurRenderConversionCorrection){
   window.lajurRenderConversionCorrection(root,data.correction);
   const details=node('details',undefined,{'data-correction-calculation':''});details.append(node('summary','Rincian perhitungan setelah membalik konversi asal dan jurnal pengganti'),node('p','Saldo pada rincian ini adalah saldo yang dipulihkan setelah konversi asal dibalik, bukan saldo gudang saat ini. Simpan juga mencatat jurnal pembalik asal pada tanggal yang sama.'));
   impact=node('div');details.append(impact);root.append(details);
  }
  if(policy){
   impact.append(node('p','Metode '+methodName(s.metode)+' berlaku konsisten dalam perusahaan, dihitung per barang–gudang. Aktivasi tidak mengubah jumlah/nilai stok atau mencatat jurnal.',{class:'impact-total'}));
   for(const i of s.pasangan||[])impact.append(node('p',(i.gudang?.kode||i.gudang||'')+' · '+(i.produk?.sku||i.sku||'')+': '+quantity(i.jumlah)+' · '+money(i.nilai)));
   for(const i of s.kontrol||[])impact.append(node('p',i.akun+' · '+(i.nama||'')+': stok '+money(i.stok)+'; GL '+money(i.gl)+'; GL − stok '+money(i.selisih)));
   impact.append(node('p','Saldo biaya peralihan menjadi dasar finansial, bukan lot fisik atau rekonstruksi pembelian lama. Dokumen stok yang sudah menjadi dasar tidak dapat langsung diubah/dihapus. Pembayaran pembelian tetap tersedia. Perubahan metode setelah aktivasi belum didukung.'));
   return;
  }
  impact.append(node('p','Total nilai seluruh hasil '+money(s.total_hasil)+' = bahan '+money(s.total_bahan)+' + biaya produksi aktual '+money(s.total_biaya)+'.',{class:'impact-total'}));
  impact.append(node('p','Metode '+methodName(s.metode)+' · gudang '+s.gudang.kode+' · '+s.gudang.nama+'. Kas, utang dan pendapatan tidak berubah.'));
  if(s.rincian_bahan?.length){const details=node('details');details.append(node('summary','Rincian isian bahan dan konversi satuan saat dicatat'));for(const r of s.rincian_bahan)details.append(node('p',r.sku+' · '+r.nama+': '+quantity(r.jumlah)+' '+r.satuan+' = '+quantity(r.jumlah_dasar)+' '+r.dasar+'; rasio '+r.rasio_satuan+':'+r.rasio_dasar));impact.append(details);}
  for(const i of s.bahan){
   const section=node('div');section.append(node('h3',i.sku+' · '+i.nama),node('p','Dipakai '+quantity(i.jumlah_dasar)+' '+i.dasar+'; biaya '+money(i.nilai)),node('p','Setelah bahan dipakai, sebelum hasil masuk: '+quantity(i.saldo.jumlah)+' → '+quantity(i.sesudah_jumlah)+' '+i.dasar+'; nilai '+money(i.saldo.nilai)+' → '+money(i.sesudah_nilai)));
   if(i.sumber?.length){const details=node('details');details.append(node('summary','Dasar biaya bahan'));for(const c of i.sumber)details.append(node('p',(c.label||c.id||'Sumber biaya')+': '+quantity(c.jumlah)+' · '+money(c.nilai)));section.append(details);}
   impact.append(section);
  }
  const o=s.hasil;impact.append(node('h3','Hasil utama'),node('p',o.sku+' · '+o.nama+': '+quantity(o.jumlah_dasar)+' '+o.dasar+' · '+money(o.nilai)),node('p','Saldo akhir barang hasil: '+quantity(o.saldo.jumlah)+' → '+quantity(o.sesudah_jumlah)+' '+o.dasar+'; nilai '+money(o.saldo.nilai)+' → '+money(o.sesudah_nilai)+'. Sudah termasuk bahan dengan SKU yang sama.'));
  if(s.alokasi){impact.append(node('h3','Alokasi nilai biaya eksplisit'),node('p','Dasar: '+(s.alokasi.dasar||'Satu hasil utama')+'. Hasil samping '+money(s.alokasi.total_samping)+'; sisa untuk hasil utama '+money(s.alokasi.nilai_utama)+'.'));
   for(const r of s.hasil_samping||[]){impact.append(node('h3','Hasil samping: '+r.sku+' · '+r.nama));
    if(r.tidak_dihasilkan){impact.append(node('p','Dinyatakan tidak dihasilkan: jumlah 0, biaya 0; tidak ada gerakan stok.'));continue;}
    impact.append(node('p',quantity(r.jumlah)+' '+r.satuan+' = '+quantity(r.jumlah_dasar)+' '+r.dasar+' · '+money(r.nilai)),node('p','Saldo akhir: '+quantity(r.saldo.jumlah)+' → '+quantity(r.sesudah_jumlah)+' '+r.dasar+'; nilai '+money(r.saldo.nilai)+' → '+money(r.sesudah_nilai)+'. Sudah termasuk bahan dengan SKU yang sama.'));
   }
  }
  for(const c of s.biaya)impact.append(node('p','Biaya produksi aktual '+c.akun+' · '+c.nama+': '+money(c.nilai)));
  if(s.jurnal?.length){const wrap=node('div',undefined,{class:'table-wrap'}),table=node('table'),caption=node('caption',data.correction?'Jurnal pengganti yang akan dicatat':'Jurnal yang akan dicatat'),head=node('thead'),tr=node('tr');for(const label of ['Akun','Debit','Kredit'])tr.append(node('th',label,{scope:'col'}));head.append(tr);table.append(caption,head);const body=node('tbody');for(const j of s.jurnal){const r=node('tr');r.append(node('td',j.akun+' · '+j.nama),node('td',money(j.debit)),node('td',money(j.kredit)));body.append(r);}table.append(body);wrap.append(table);impact.append(wrap);}
  else impact.append(node('p','Tidak ada jurnal buatan bernilai nol; perpindahan nilai bersih antar akun adalah nol.'));
  impact.append(node('p','Bahan bruto dipakai sebelum hasil ditambahkan. Formula bertingkat tidak diproduksi otomatis. Biaya produksi dikreditkan ke akun produksi; realisasi dibukukan terpisah melalui Biaya.'));
  form.dispatchEvent(new CustomEvent('lajur:conversion-quote',{detail:data}));
 }
 const engine=initializeStockForm({lookupURL:'/manufaktur/konversi/pilihan',statusURL:key=>(form.dataset.statusBase||(policy?'/manufaktur/konversi/pengaturan/status/':'/manufaktur/konversi/status/'))+encodeURIComponent(key),isReady:()=>policy?Boolean(form.elements.namedItem('metode')?.value):['gudang','tanggal','jumlah_hasil','satuan_hasil'].every(k=>Boolean(form.elements.namedItem(k)?.value)),message:policy?'Pilih metode dan periksa dampak aktivasinya.':'Lengkapi jumlah aktual untuk menghitung kebutuhan bahan dan nilai hasil.',render,renderPartial,onFailure:data=>{if(basis)basis.replaceChildren(node('h2','Dasar biaya belum dapat dihitung'),node('p',data.error||'Periksa bahan, gudang, formula dan tanggal.'));},onInvalidate:()=>{form.dispatchEvent(new CustomEvent('lajur:conversion-invalid'));if(basis)basis.replaceChildren(node('h2','Dasar biaya bahan aktual'),node('p','Menunggu perhitungan biaya terbaru…'));if(mainCost)mainCost.textContent='Belum dihitung';},
  onPick:(picker,data)=>{if(picker.dataset.kind==='gudang'){form.elements.namedItem('label_gudang').value=data?.label||'';}const row=picker.closest('[data-row]');if(!row||!data?.units)return;const unit=row.querySelector(picker.closest('[data-samping]')?'select[name=samping_satuan]':'select[name=bahan_satuan]');if(unit)unit.replaceChildren(...data.units.map(u=>new Option(u.label,u.code,false,u.code===data.base)));}
 });
 if(!engine||engine.uncertain||policy)return;
 const costs=form.querySelector('[data-costs]'),sides=form.querySelector('[data-samping]');
 function renumber(){for(const [container,label]of [[area,'Bahan'],[costs,'Biaya aktual'],...(sides?[[sides,'Hasil samping']]:[])]){const rows=[...container.querySelectorAll('[data-row]')];rows.forEach((r,i)=>{r.querySelector('legend').textContent=label+' '+(i+1);const remove=r.querySelector('[data-remove]');if(remove)remove.disabled=container===area&&rows.length<=1;});const add=form.querySelector(container===area?'[data-add]':container===sides?'[data-add-side]':'[data-add-cost]');if(add)add.disabled=rows.length>=20;}const note=form.querySelector('[data-plan-status]');if(note&&!costs.querySelector('[data-row]'))note.textContent='Biaya rencana belum dimasukkan sebagai biaya aktual. Pilih Gunakan biaya rencana jika sesuai, atau tambahkan biaya aktual sendiri.';}
 function append(container,template){if(container.querySelectorAll('[data-row]').length>=20)return null;container.append(form.querySelector(template).content.cloneNode(true));const row=container.lastElementChild;row.querySelectorAll('[data-picker]').forEach(engine.setupPicker);renumber();return row;}
 form.querySelector('[data-add]')?.addEventListener('click',()=>{const row=append(area,'[data-item-template]');row?.querySelector('select')?.focus();engine.schedule();});
 form.querySelector('[data-add-cost]')?.addEventListener('click',()=>{const row=append(costs,'[data-cost-template]');row?.querySelector('select')?.focus();engine.schedule();});
 for(const container of [area,costs,...(sides?[sides]:[])])container.addEventListener('click',event=>{if(!event.target.matches('[data-remove]'))return;if(container===area&&area.querySelectorAll('[data-row]').length<=1)return;const row=event.target.closest('[data-row]'),focus=row.previousElementSibling?.querySelector('select')||form.querySelector(container===area?'[data-add]':container===sides?'[data-add-side]':'[data-add-cost]');row.remove();renumber();focus?.focus();engine.schedule();});
 form.querySelector('[data-use-plan]')?.addEventListener('click',event=>{
  if(costs.querySelector('[data-row]')){form.querySelector('[data-plan-status]').textContent='Biaya aktual sudah diisi. Pertahankan atau ubah baris tersebut; rencana tidak menimpanya.';return;}
  const plan=JSON.parse(form.querySelector('[data-planned-costs]')?.textContent||'[]');
  for(const p of plan){const row=append(costs,'[data-cost-template]');if(!row)break;const account=row.querySelector('select[name=biaya_akun]');if(![...account.options].some(o=>o.value===p.akun))account.add(new Option(p.akun+' · '+p.nama,p.akun));account.value=p.akun;row.querySelector('[name=biaya_nilai]').value=p.nilai_rupiah;}
  form.querySelector('[data-plan-status]').textContent='Rencana disalin ke biaya aktual atas pilihan Anda. Periksa jumlahnya sebelum Simpan.';renumber();engine.schedule();
 });
 form.querySelector('[data-add-side]')?.addEventListener('click',()=>{const row=append(sides,'[data-side-template]');row?.querySelector('select')?.focus();engine.schedule();});
 sides?.addEventListener('click',event=>{if(!event.target.matches('[data-zero-side]'))return;const row=event.target.closest('[data-row]');row.querySelector('[name=samping_jumlah]').value='0';row.querySelector('[name=samping_nilai]').value='0';engine.schedule();});
 renumber();
''')
