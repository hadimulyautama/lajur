"""Read-only inventory filter port for the existing single SearchSelect UI.
No stock math, SQL, posting, endpoints or shared React component changes.
"""
SCRIPT=r'''<script>(()=>{
 const form=document.currentScript.previousElementSibling;
 if(!form?.matches('form[data-stock-filter][data-ready="1"]'))return;
 const box=form.querySelector('[data-picker]'),select=box?.querySelector('select[name="barang"]');
 const main=form.closest('main[data-company][data-actor]');
 if(!box||!select||!main)return;
 const company=main.dataset.company,actor=main.dataset.actor;
 const cache=new Map([...select.options].filter(x=>x.value).map(x=>[x.value,{value:x.value,label:x.textContent}]));
 const context=()=>company+'|'+actor;
 box.lajurChoicePort={
  context,
  selected:()=>cache.get(select.value)||null,
  commit:item=>{
   if(item){cache.set(item.value,item);if(![...select.options].some(x=>x.value===item.value))select.append(new Option(item.label,item.value));}
   select.value=item?.value||'';
  },
  load:async(query,page,signal)=>{
   if(main.dataset.company!==company||main.dataset.actor!==actor)throw Object.assign(new Error('Perusahaan atau akses berubah.'),{status:409});
   const url=new URL('/persediaan/saldo-awal/pilihan',location.origin);
   url.search=new URLSearchParams({jenis:'barang',company,q:query,page:String(page),scope:'inventory_history'}).toString();
   const response=await fetch(url,{credentials:'same-origin',cache:'no-store',signal});
   if(response.redirected)throw Object.assign(new Error('Masuk kembali untuk memuat pilihan.'),{status:401});
   if(!response.ok)throw Object.assign(new Error('Pilihan barang belum dapat dimuat.'),{status:response.status});
   const data=await response.json();
   // Integration gate: the existing reader owner must explicitly support and
   // acknowledge this read-only archived/history scope. Never accept a silently
   // ignored flag and omit historical products from search.
   if(data.scope!=='inventory_history')throw new Error('Pencarian histori persediaan belum terpasang lengkap.');
   if(main.dataset.company!==company||main.dataset.actor!==actor)throw Object.assign(new Error('Perusahaan atau akses berubah.'),{status:409});
   if(!Array.isArray(data.items)||typeof data.more!=='boolean'||(data.page!==undefined&&data.page!==page)||data.items.some(x=>typeof x.value!=='string'||typeof x.label!=='string'))throw new Error('Bentuk pilihan barang tidak sesuai.');
   for(const item of data.items||[])cache.set(item.value,item);
   return data;
  }
 };
 select.addEventListener('change',event=>{
  const reason=event.detail?.lajurChoiceReason;
  if(reason==='select'||reason==='clear')requestAnimationFrame(()=>{
   if(!form.isConnected||main.dataset.company!==company||main.dataset.actor!==actor)return;
   if(form.querySelector('[data-choice-invalid="1"]'))return;
   form.requestSubmit();
  });
 });
 form.addEventListener('submit',event=>{
  if(form.querySelector('[data-choice-invalid="1"]')){event.preventDefault();form.querySelector('[role="combobox"]')?.focus();}
 });
 box.dataset.lajurChoiceReady='1';
})();</script>'''
