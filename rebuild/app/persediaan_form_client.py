"""Inventory form interaction engine; module hooks are trusted static source."""
CORE=r'''const form=document.currentScript.previousElementSibling;
 if(!form||form.tagName!=='FORM'||form.dataset.loading==='1')return;
 const area=form.querySelector('[data-items]'),impact=form.querySelector('[data-impact]'),save=form.querySelector('[data-save]');
 const defaults=JSON.parse(form.querySelector('[data-choices]')?.textContent||'{}');
 const node=(tag,text,attrs={})=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;for(const[k,v]of Object.entries(attrs))e.setAttribute(k,v);return e;};
 const failure=(data,fallback)=>typeof data.error==='string'?data.error:typeof data.detail==='string'?data.detail:fallback;
 const quantity=n=>String(n).replace('.',',');
 const money=n=>{let v=BigInt(String(n)),negative=v<0n;if(negative)v=-v;const whole=(v/100n).toString().replace(/\B(?=(\d{3})+(?!\d))/g,'.'),cent=(v%100n).toString().padStart(2,'0');return(negative?'−':'')+'Rp '+whole+(cent==='00'?'':','+cent);};
 function initializeStockForm(options){
  if(!impact||!save)return;
  function submittedStatus(message){
   for(const link of form.querySelectorAll('[data-stock-cancel]'))link.replaceWith(node('span',message,{'data-engine-submitted-status':'1',role:'status'}));
   for(const status of form.querySelectorAll('[data-engine-submitted-status]'))status.textContent=message;
  }
  if(form.dataset.uncertain==='1'){
   let submitting=false;
   form.addEventListener('submit',event=>{
    if(submitting||event.submitter?.dataset.retry===undefined){event.preventDefault();return;}
    submittedStatus('Penyimpanan sedang diproses…');submitting=true;event.submitter.disabled=true;event.submitter.textContent='Memeriksa dan menyimpan isian yang sama…';
   });addEventListener('pageshow',event=>{if(event.persisted){submittedStatus('Penyimpanan sudah dikirim. Periksa hasilnya.');submitting=false;const retry=form.querySelector('[data-retry]');if(retry){retry.disabled=false;retry.textContent='Coba simpan isian yang sama';}}});return {uncertain:true};
  }
  let sequence=0,controller,timer,submitting=false,submittedEntries;
  function invalidate(message=options.message){
   ++sequence;controller?.abort();form.elements.namedItem('fingerprint').value='';save.disabled=true;
   options.onInvalidate?.(message);
   impact.replaceChildren(node('p',message));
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
  function units(data){options.onPick?.(picker,data);}
  select.addEventListener('change',event=>{const item=cache.get(select.value);describe(picker,item);if(!['edit','restore','scope'].includes(event.detail?.lajurChoiceReason))units(item);schedule();});
  describe(picker,cache.get(select.value));
  async function lookup(next,external=false){
   page=next;const current=++ticket;abort?.abort();abort=new AbortController();state.textContent='Mencari…';
   const params=new URLSearchParams({jenis:picker.dataset.kind,company:form.elements.namedItem('company').value,q:search?.value||'',page:String(page)});
   if(select.value)params.set('selected',select.value);
   options.lookupParams?.(params,picker);
   try{
    const response=await fetch(options.lookupURL+'?'+params,{credentials:'same-origin',cache:'no-store',signal:abort.signal});
    const data=await response.json();if(current!==ticket)return;if(!response.ok)throw Object.assign(new Error(failure(data,'Pilihan belum dapat dimuat.')),{status:response.status});
    const old=select.value,previous=cache.get(old);for(const item of data.items)cache.set(item.value,item);
    const items=[...data.items];if(old&&!items.some(x=>x.value===old)&&previous)items.unshift(previous);
    select.replaceChildren(new Option('Pilih '+(picker.dataset.kind==='barang'?'barang':picker.dataset.kind==='gudang'?'gudang':picker.dataset.kind==='pemasok'?'pemasok':picker.dataset.kind==='pelanggan'?'pelanggan':picker.dataset.kind==='penanggung'?'penanggung jawab':picker.dataset.kind==='pajak'?'pajak pembelian':'akun'),''),...items.map(x=>new Option(x.label,x.value,false,x.value===old)));
    select.value=old;describe(picker,cache.get(old));
    picker.querySelector('[data-previous]').disabled=page<=1;picker.querySelector('[data-next]').disabled=!data.more;
    state.textContent=data.items.length?'Pilihan dimuat. Pilihan sebelumnya dan isian formulir tetap.':'Tidak ada pilihan yang cocok. Ubah pencarian atau periksa master.';return data;
   }catch(error){if(current===ticket&&error.name!=='AbortError')state.textContent=error.message||'Pilihan belum dapat dimuat.';if(external)throw error;}
  }
  picker.lajurChoicePort={
   load:async(query,number,signal)=>{if(signal.aborted)throw new DOMException('Cancelled','AbortError');if(search)search.value=query;const stop=()=>{++ticket;abort?.abort();};signal.addEventListener('abort',stop,{once:true});try{const data=await lookup(number,true);if(!data)throw new DOMException('Cancelled','AbortError');return data;}finally{signal.removeEventListener('abort',stop);}},
   selected:()=>cache.get(select.value)||(select.value?{value:select.value,label:select.selectedOptions[0]?.textContent||select.value}:null),
   commit:item=>{if(item){cache.set(item.value,item);if(![...select.options].some(x=>x.value===item.value))select.append(new Option(item.label,item.value));}select.value=item?.value||'';}
  };picker.dataset.lajurChoiceReady='1';
  picker.querySelector('[data-search]')?.addEventListener('click',()=>lookup(1));
  picker.querySelector('[data-previous]')?.addEventListener('click',()=>lookup(Math.max(1,page-1)));
  picker.querySelector('[data-next]')?.addEventListener('click',()=>lookup(page+1));
  search?.addEventListener('keydown',event=>{if(event.key==='Enter'){event.preventDefault();lookup(1);}});
 }

  async function preview(){
   if(submitting||form.dataset.uncertain==='1')return;
   if(options.isReady&&!options.isReady()){invalidate();return;}
   clearTimeout(timer);invalidate('Menghitung dampak…');const current=sequence;controller=new AbortController();
   const body=new URLSearchParams();for(const[k,v]of new FormData(form))body.append(k,String(v));
   try{
    const response=await fetch(form.action+'/pratinjau',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/x-www-form-urlencoded'},body,signal:controller.signal});
    const data=await response.json();if(current!==sequence||submitting||form.dataset.uncertain==='1')return;
    if(!response.ok){impact.replaceChildren(node('p',failure(data,'Dampak belum dapat dihitung. Periksa isian.')));options.onFailure?.(data);return;}
    if(data.snapshot?.partial===true&&typeof options.renderPartial==='function'){options.renderPartial(data);return;}
    if(typeof data.fingerprint!=='string'||!(/^[0-9a-f]{64}$/).test(data.fingerprint))throw new Error('Dampak tidak lengkap');
    options.render(data);form.elements.namedItem('fingerprint').value=data.fingerprint;save.disabled=form.dataset.writable!=='1';
   }catch(error){if(current===sequence&&error.name!=='AbortError')impact.replaceChildren(node('p','Dampak belum dapat dimuat. Isian tetap. Gunakan Hitung dampak untuk mencoba lagi.'));}
  }
  function schedule(){if(submitting||form.dataset.uncertain==='1')return;invalidate();clearTimeout(timer);timer=setTimeout(preview,350);}
  form.querySelectorAll('[data-picker]').forEach(setupPicker);
  form.addEventListener('input',event=>{if(!event.target.matches('[data-query]'))schedule();});
  form.addEventListener('change',event=>{if(event.target.name==='satuan')schedule();});
  form.addEventListener('submit',event=>{
   if(submitting){event.preventDefault();return;}
   if(form.dataset.uncertain==='1'){
    if(event.submitter?.dataset.retry===undefined){event.preventDefault();return;}
    submittedStatus('Penyimpanan sedang diproses…');submitting=true;event.submitter.disabled=true;event.submitter.textContent='Memeriksa dan menyimpan isian yang sama…';return;
   }
   if(event.submitter?.dataset.preview!==undefined){event.preventDefault();preview();return;}
   if(!form.elements.namedItem('fingerprint').value){event.preventDefault();preview();return;}
   submittedEntries=[...new FormData(form)].map(([k,v])=>[k,String(v)]);
   submittedStatus('Penyimpanan sedang diproses…');
   // Freeze visible values and submit the exact captured successful controls.
   // Disabling a field without this transport would remove it from native POST.
   const transport=node('div',undefined,{'data-engine-transport':'1'});
   for(const field of form.querySelectorAll('input,select,textarea,button'))field.disabled=true;
   for(const[name,value]of submittedEntries)transport.append(node('input',undefined,{type:'hidden',name,value}));
   form.append(transport);
   submitting=true;clearTimeout(timer);controller?.abort();++sequence;save.disabled=true;save.textContent='Menyimpan…';
  });
  addEventListener('pageshow',event=>{
   if(!event.persisted||!submittedEntries)return;
   submittedStatus('Penyimpanan sudah dikirim. Periksa hasilnya.');
   submitting=false;clearTimeout(timer);controller?.abort();++sequence;
   let recovery=form.querySelector('[data-engine-recovery]');
   if(!recovery){
    // A cached submitted form must replay its original body, never invent a request.
    form.dataset.uncertain='1';for(const field of form.querySelectorAll('input,select,textarea,button'))field.disabled=true;
    recovery=node('div',undefined,{'data-engine-recovery':'1'});
    for(const[name,value]of submittedEntries)recovery.append(node('input',undefined,{type:'hidden',name,value}));
    recovery.append(node('p','Formulir ini pernah dikirim. Periksa hasil atau coba simpan isian yang sama; isian dikunci agar tidak tercatat ganda.',{role:'status'}));
    const key=submittedEntries.find(([name])=>name==='permintaan')?.[1];
    if(key&&options.statusURL)recovery.append(node('a','Periksa hasil (tab baru)',{href:options.statusURL(key),target:'_blank',rel:'noopener'}));
    recovery.append(node('button','Coba simpan isian yang sama',{type:'submit','data-retry':'1'}));if(options.recoveryAtTop)form.prepend(recovery);else form.append(recovery);
   }
   const retry=recovery.querySelector('[data-retry]');retry.disabled=false;retry.textContent='Coba simpan isian yang sama';
  });
  if(options.autoStart!==false&&form.elements.namedItem('fingerprint').value==='')schedule();
  return {schedule,setupPicker,preview,invalidate,uncertain:false};
 }
'''


def script(module_source):
    return '<script>(()=>{'+CORE+'\n'+module_source+'\n})();</script>'
