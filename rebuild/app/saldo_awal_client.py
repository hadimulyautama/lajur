"""Local form editing and read-only lookups/preview. Only native Save posts the book."""
SCRIPT=r'''<script>(()=>{
 const form=document.currentScript.previousElementSibling;
 if(!form||form.dataset.loading==='1')return;
 const area=form.querySelector('[data-items]'),impact=form.querySelector('[data-impact]'),save=form.querySelector('[data-save]');
 let sequence=0,controller,timer;
 const defaults=JSON.parse(form.querySelector('[data-choices]')?.textContent||'{}');
 const node=(tag,text,attrs={})=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;for(const[k,v]of Object.entries(attrs))e.setAttribute(k,v);return e;};
 const failure=(data,fallback)=>typeof data.error==='string'?data.error:typeof data.detail==='string'?data.detail:fallback;
 const quantity=n=>String(n).replace('.',',');
 const money=n=>{let v=BigInt(String(n)),negative=v<0n;if(negative)v=-v;const whole=(v/100n).toString().replace(/\B(?=(\d{3})+(?!\d))/g,'.'),cent=(v%100n).toString().padStart(2,'0');return(negative?'−':'')+'Rp '+whole+(cent==='00'?'':','+cent);};
 if(form.dataset.uncertain==='1'){
  form.addEventListener('submit',event=>{
   if(event.submitter?.dataset.retry===undefined){event.preventDefault();return;}
   event.submitter.disabled=true;event.submitter.textContent='Memeriksa dan menyimpan isian yang sama…';
  });
  return;
 }
 function invalidate(message='Lengkapi baris untuk menghitung dampak.'){
  ++sequence;controller?.abort();form.elements.namedItem('fingerprint').value='';save.disabled=true;
  impact.replaceChildren(node('p',message));
 }
 function updateRows(){
  const rows=[...area.querySelectorAll('[data-row]')];rows.forEach((r,i)=>{r.querySelector('legend').textContent='Barang '+(i+1);const remove=r.querySelector('[data-remove]');if(remove)remove.disabled=rows.length===1;});
  const add=form.querySelector('[data-add]');if(add)add.disabled=rows.length>=20;
 }
 function describe(picker,data){
  const note=picker.querySelector('[data-picked-note]');if(!note)return;
  if(!data){note.textContent='Pilih data yang sesuai.';return;}
  note.textContent=data.label+(data.location?' · Lokasi fisik: '+data.location:'')+(data.asset?' · Akun aset: '+data.asset:'');
 }
 function setupPicker(picker){
  const select=picker.querySelector('select'),search=picker.querySelector('[data-query]'),state=picker.querySelector('[data-pick-state]');
  if(!select||picker.dataset.bound)return;picker.dataset.bound='1';
  const initial=picker.querySelector('[data-options]');let cache=new Map((initial?JSON.parse(initial.textContent):(defaults[picker.dataset.kind]||[])).map(x=>[x.value,x]));
  let ticket=0,abort,page=1;
  function units(data){
   const row=picker.closest('[data-row]');if(!row||!data?.units)return;
   const unit=row.querySelector('select[name=satuan]');if(!unit)return;
   unit.replaceChildren(...data.units.map(u=>new Option(u.label,u.code,false,u.code===data.base)));
  }
  select.addEventListener('change',()=>{const item=cache.get(select.value);describe(picker,item);units(item);schedule();});
  describe(picker,cache.get(select.value));
  async function lookup(next){
   page=next;const current=++ticket;abort?.abort();abort=new AbortController();state.textContent='Mencari…';
   const params=new URLSearchParams({jenis:picker.dataset.kind,company:form.elements.namedItem('company').value,q:search?.value||'',page:String(page)});
   if(select.value)params.set('selected',select.value);
   try{
    const response=await fetch('/persediaan/saldo-awal/pilihan?'+params,{credentials:'same-origin',cache:'no-store',signal:abort.signal});
    const data=await response.json();if(current!==ticket)return;if(!response.ok)throw new Error(failure(data,'Pilihan belum dapat dimuat.'));
    const old=select.value,previous=cache.get(old);for(const item of data.items)cache.set(item.value,item);
    const items=[...data.items];if(old&&!items.some(x=>x.value===old)&&previous)items.unshift(previous);
    select.replaceChildren(new Option('Pilih '+(picker.dataset.kind==='barang'?'barang':picker.dataset.kind==='gudang'?'gudang':'akun'),''),...items.map(x=>new Option(x.label,x.value,false,x.value===old)));
    select.value=old;describe(picker,cache.get(old));
    picker.querySelector('[data-previous]').disabled=page<=1;picker.querySelector('[data-next]').disabled=!data.more;
    state.textContent=data.items.length?'Pilihan dimuat. Pilihan sebelumnya dan isian formulir tetap.':'Tidak ada pilihan yang cocok. Ubah pencarian atau periksa master.';
   }catch(error){if(current===ticket&&error.name!=='AbortError')state.textContent=error.message||'Pilihan belum dapat dimuat.';}
  }
  picker.querySelector('[data-search]')?.addEventListener('click',()=>lookup(1));
  picker.querySelector('[data-previous]')?.addEventListener('click',()=>lookup(Math.max(1,page-1)));
  picker.querySelector('[data-next]')?.addEventListener('click',()=>lookup(page+1));
  search?.addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();lookup(1);}});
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
  form.elements.namedItem('fingerprint').value=data.fingerprint;save.disabled=form.dataset.writable!=='1';
 }
 async function preview(){
  clearTimeout(timer);invalidate('Menghitung dampak…');const current=sequence;controller=new AbortController();
  const body=new URLSearchParams();for(const[k,v]of new FormData(form))body.append(k,String(v));
  try{
   const response=await fetch(form.action+'/pratinjau',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/x-www-form-urlencoded'},body,signal:controller.signal});
   const data=await response.json();if(current!==sequence)return;
   if(!response.ok){impact.replaceChildren(node('p',failure(data,'Dampak belum dapat dihitung. Periksa isian.')));if(data.root)impact.append(node('a','Buka saldo awal yang sudah ada',{href:'/persediaan/saldo-awal/'+data.root}));return;}
   render(data);
  }catch(error){if(current===sequence&&error.name!=='AbortError')impact.replaceChildren(node('p','Dampak belum dapat dimuat. Isian tetap. Gunakan Hitung dampak untuk mencoba lagi.'));}
 }
 function schedule(){invalidate();clearTimeout(timer);timer=setTimeout(preview,350);}
 form.querySelectorAll('[data-picker]').forEach(setupPicker);
 form.addEventListener('input',event=>{if(!event.target.matches('[data-query]'))schedule();});
 form.addEventListener('change',event=>{if(event.target.name==='satuan')schedule();});
 form.addEventListener('submit',event=>{
  if(event.submitter?.dataset.preview!==undefined){event.preventDefault();preview();return;}
  if(!form.elements.namedItem('fingerprint').value){event.preventDefault();preview();return;}
  save.disabled=true;save.textContent='Menyimpan…';
 });
 form.querySelector('[data-add]')?.addEventListener('click',()=>{
  if(area.querySelectorAll('[data-row]').length>=20)return;
  const template=form.querySelector('template[data-item-template]');const fragment=template.content.cloneNode(true);area.append(fragment);
  const row=area.lastElementChild;row.querySelectorAll('[data-picker]').forEach(setupPicker);updateRows();row.querySelector('select')?.focus();schedule();
 });
 area.addEventListener('click',event=>{if(!event.target.matches('[data-remove]'))return;const rows=area.querySelectorAll('[data-row]');if(rows.length<=1)return;const row=event.target.closest('[data-row]');const focus=row.previousElementSibling?.querySelector('select')||form.querySelector('[data-add]');row.remove();updateRows();focus?.focus();schedule();});
 updateRows();
 if(form.dataset.uncertain!=='1'&&form.elements.namedItem('fingerprint').value==='')schedule();
})();</script>'''
