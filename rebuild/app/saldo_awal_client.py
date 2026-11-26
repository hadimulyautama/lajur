"""Opening-specific impact and row hooks over the shared inventory controller."""
from .persediaan_form_client import script
SCRIPT=script(r''' function updateRows(){
  const rows=[...area.querySelectorAll('[data-row]')];rows.forEach((r,i)=>{r.querySelector('legend').textContent='Barang '+(i+1);const remove=r.querySelector('[data-remove]');if(remove)remove.disabled=rows.length===1;});
  const add=form.querySelector('[data-add]');if(add)add.disabled=rows.length>=20;
 }
 function render(data){
  const snap=data.snapshot;impact.replaceChildren(node('h2','Dampak penyimpanan'));
  if(data.before){impact.append(node('p','Nilai sumber '+money(data.before.total)+' → pengganti '+money(snap.total)+'. Perubahan nilai '+money(BigInt(snap.total)-BigInt(data.before.total))+'. Jurnal sumber dibalik otomatis, lalu pengganti dicatat pada tanggal asal.'));}
  if(data.before?.equity)impact.append(node('p','Akun ekuitas sumber: '+data.before.equity.kode+' · '+data.before.equity.nama+' → pengganti: '+snap.ekuitas.kode+' · '+snap.ekuitas.nama));
  if(!data.before)impact.append(node('p','Menambah persediaan dan satu jurnal baru; tidak mengambil alih saldo GL atau impor lama.'));
  for(const i of snap.item){const old=data.before?.items.find(x=>x.produk===i.produk);impact.append(node('p',i.sku+' · '+i.nama+': '+(old?quantity(old.jumlah_dasar)+' → ':'')+quantity(i.jumlah_dasar)+' '+i.dasar+'; nilai '+(old?money(old.nilai)+' → ':'')+money(i.nilai)));}
  impact.append(node('p','Total debit: '+money(snap.total),{class:'impact-total'}),node('p','Total kredit: '+money(snap.total),{class:'impact-total'}),node('p','Akun ekuitas: '+snap.ekuitas.kode+' · '+snap.ekuitas.nama));
  const table=node('table'),caption=node('caption',data.before?'Jurnal pengganti':'Jurnal saldo awal'),head=node('thead'),tr=node('tr');
  for(const label of ['Akun','Debit','Kredit'])tr.append(node('th',label,{scope:'col'}));head.append(tr);table.append(caption,head);
  const body=node('tbody');for(const line of data.lines){const r=node('tr');r.append(node('td',line.code+' · '+line.name),node('td',line.debit==='0'?'—':money(line.debit)),node('td',line.credit==='0'?'—':money(line.credit)));body.append(r);}table.append(body);
  const wrap=node('div',undefined,{class:'table-wrap',role:'region',tabindex:'0','aria-label':caption.textContent});wrap.append(table);impact.append(node('p','Geser tabel untuk melihat semua kolom. Tabel juga dapat digeser dengan keyboard.',{class:'table-hint'}),wrap);
  if(data.controls.length){const details=node('details'),summary=node('summary','Saldo akun sebelum Simpan: seluruh gudang perusahaan');details.append(summary);
   for(const c of data.controls)details.append(node('p',c.code+' · '+c.name+': stok '+money(c.stock)+'; GL '+money(c.gl)+'; selisih GL−stok '+money(c.difference)));
   details.append(node('p','Saldo dibaca pada tanggal pembukaan saat pratinjau. Dokumen baru menambah GL dan stok; selisih existing tidak dihapus otomatis.'));impact.append(details);}
 }

 const engine=initializeStockForm({statusURL:key=>'/persediaan/saldo-awal/status/'+encodeURIComponent(key),lookupURL:'/persediaan/saldo-awal/pilihan',message:'Lengkapi baris untuk menghitung dampak.',render,
  onFailure:data=>{if(data.root)impact.append(node('a','Buka saldo awal yang sudah ada',{href:'/persediaan/saldo-awal/'+data.root}));},
  onPick:(picker,data)=>{const row=picker.closest('[data-row]');if(!row||!data?.units)return;const unit=row.querySelector('select[name=satuan]');if(!unit)return;unit.replaceChildren(...data.units.map(u=>new Option(u.label,u.code,false,u.code===data.base)));}
 });
 if(!engine||engine.uncertain)return;
 const {schedule,setupPicker}=engine;
 form.querySelector('[data-add]')?.addEventListener('click',()=>{
  if(area.querySelectorAll('[data-row]').length>=20)return;
  const template=form.querySelector('template[data-item-template]');const fragment=template.content.cloneNode(true);area.append(fragment);
  const row=area.lastElementChild;row.querySelectorAll('[data-picker]').forEach(setupPicker);updateRows();row.querySelector('select')?.focus();schedule();
 });
 area.addEventListener('click',event=>{if(!event.target.matches('[data-remove]'))return;const rows=area.querySelectorAll('[data-row]');if(rows.length<=1)return;const row=event.target.closest('[data-row]');const focus=row.previousElementSibling?.querySelector('select')||form.querySelector('[data-add]');row.remove();updateRows();focus?.focus();schedule();});
 updateRows();
''')
