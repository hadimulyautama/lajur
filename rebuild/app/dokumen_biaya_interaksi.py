"""Progressive enhancement: ephemeral payment defaults and read-only live preview."""
FORM_BEHAVIOR = r'''<style>
.biaya-editor [hidden]{display:none!important}.biaya-editor .form-grid>*{min-width:0}
/* Native fallback choices keep their full value and a six-pixel focus allowance. */
.biaya-editor .biaya-field:not(:has(>[data-lajur-choice-root])){overflow:hidden;padding:6px;margin:-6px}
.biaya-js-only input[type=checkbox]{width:auto;min-height:20px;margin-right:10px}
.biaya-editor .biaya-layout{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:22px;align-items:start}
.biaya-editor .biaya-summary{position:sticky;top:20px;min-width:0}
.biaya-editor .biaya-summary dl{margin:16px 0}.biaya-summary dl>div{display:flex;justify-content:space-between;gap:12px;margin:12px 0;flex-wrap:wrap}
.biaya-summary .biaya-inline-totals dd{margin:0;font-weight:750;white-space:nowrap;font-variant-numeric:tabular-nums}
.biaya-summary .biaya-total dt{font-size:13px}.biaya-summary .biaya-total dd{font-size:clamp(17px,1.5vw,23px)}.biaya-summary .biaya-total{border-bottom:1px solid #d5e1d8;padding-bottom:16px}
.biaya-summary button[data-save-direct]{width:100%;margin-top:14px;min-height:46px}
.biaya-summary .secondary{background:transparent;color:#22513e;border:1px solid #a4bcaf;width:100%;margin:10px 0;min-height:44px}
.biaya-summary .cancel{display:block;text-align:center;padding:12px}.biaya-editor .biaya-default{padding:16px;border-radius:10px;background:#edf4ef}
.biaya-editor input[type=checkbox]{accent-color:#22513e}.biaya-editor label.biaya-js-only,.biaya-default label{display:flex;align-items:center;min-height:44px;gap:8px}.biaya-editor button,.biaya-editor select{min-height:44px}
.biaya-summary details summary{cursor:pointer;padding:12px 0}.biaya-summary details .expense-review{padding:0;box-shadow:none}
.biaya-summary details .review-totals{grid-template-columns:1fr}.biaya-summary details .review-item dl{grid-template-columns:1fr}
.biaya-editor .biaya-contact-search{margin-top:24px}.biaya-editor .biaya-form-fields{min-width:0}
@media(max-width:1100px){.biaya-editor .biaya-layout{grid-template-columns:1fr}.biaya-editor .biaya-summary{position:static}}
@media(max-width:480px){.biaya-summary .biaya-total{font-size:21px}.biaya-editor .biaya-item{padding:12px 10px}}
</style><script>
(()=>{
 function init(form){
  if(form.closest('#page-scaffold')||form.querySelector(':scope > fieldset[disabled]')||form.dataset.ready)return;form.dataset.ready='1';
  const summary=form.querySelector('[data-inline-preview]'),status=form.querySelector('[data-preview-status]'),save=form.querySelector('[data-save-direct]');
  const context=form.elements.namedItem('ui_pembayaran');let ui=JSON.parse(context.value);
  const later=form.querySelector('[data-bayar-nanti]'),rows=[...form.querySelectorAll('.biaya-item')];
  form.querySelectorAll('.biaya-js-only:not([data-preview-retry])').forEach(e=>e.hidden=false);later.checked=ui.later;
  let seq=0,timer=null,controller=null,submitting=false,validBody=null,observedBody=null,actionSeq=0,actionController=null,pendingButtons=null;
  const body=()=>{const data=new URLSearchParams(new FormData(form));data.set('aksi','periksa');data.delete('ui_pembayaran');data.delete('q');return data.toString();};
  const write=()=>{context.value=JSON.stringify(ui);};
  const retry=form.querySelector('[data-preview-retry]'),details=form.querySelector('[data-inline-details]');
  const mark=message=>{retry.hidden=true;details.replaceChildren();summary.replaceChildren(form.querySelector('[data-preview-placeholder]').content.cloneNode(true));status.textContent=message;save.disabled=true;validBody=null;};
  const invalidate=(force=false)=>{
   const current=body();if(!force&&current===observedBody)return;observedBody=current;
   seq++;clearTimeout(timer);controller?.abort();mark('Ringkasan sedang dihitung…');timer=setTimeout(preview,300);
  };
  const control=(row,name)=>row.querySelector('[name$="['+name+']"]');
  rows.forEach((row,i)=>{
   const taxKey=form.dataset.taxMaster==='1'?'pajak_id':'versi_pajak';
   const meta=ui.rows[i],custom=row.querySelector('[data-item-custom]');custom.checked=meta.custom;
   const mode=control(row,'mode_bayar');
   const show=()=>{
    const cash=mode.value==='langsung',tax=control(row,'mode_pajak').value!=='tanpa_pajak';
    mode.closest('.biaya-field').hidden=form.dataset.immediateOnly==='1'||form.dataset.payableOnly==='1'||!meta.custom;
    row.querySelector('[data-item-payment-note]').textContent=form.dataset.immediateOnly==='1'?'Bayar langsung · rekening dapat diperbaiki':form.dataset.fixedPayments==='1'?(cash?'Dibayar langsung · pembayaran asal tetap':'Terutang · pembayaran dicatat terpisah'):(meta.custom?'Khusus item ini: ':'Mengikuti dokumen: ')+(cash?'Bayar sekarang':'Bayar Nanti');
    [['akun_kas',cash],['jatuh_tempo',!cash],[taxKey,tax],['kredit_ppn',tax]].forEach(([name,relevant])=>{
     const field=control(row,name);(field.closest('.biaya-field')||field.closest('label')).hidden=(name==='akun_kas'&&form.dataset.fixedPayments==='1')||(!relevant&&!field.value);
    });
   };
   const switchMode=value=>{
    if(mode.value!==value){
     if(value==='terutang'){meta.cash=control(row,'akun_kas').value;control(row,'akun_kas').value='';control(row,'jatuh_tempo').value=meta.due;}
     else{meta.due=control(row,'jatuh_tempo').value;control(row,'jatuh_tempo').value='';control(row,'akun_kas').value=meta.cash;}
     mode.value=value;
    }show();write();
   };
   row._switchPayment=switchMode;
   custom.addEventListener('change',()=>{meta.custom=custom.checked;if(!meta.custom)switchMode(ui.later?'terutang':'langsung');write();show();});
   mode.addEventListener('change',()=>{
    // The select has already changed: cache the formerly relevant field before clearing it.
    if(mode.value==='terutang'){meta.cash=control(row,'akun_kas').value;control(row,'akun_kas').value='';control(row,'jatuh_tempo').value=meta.due;}
    else{meta.due=control(row,'jatuh_tempo').value;control(row,'jatuh_tempo').value='';control(row,'akun_kas').value=meta.cash;}
    meta.custom=true;custom.checked=true;write();show();
   });
   const taxMode=control(row,'mode_pajak'),taxVersion=control(row,taxKey),taxCredit=control(row,'kredit_ppn');
   let cachedTax={version:taxVersion.value,credit:taxCredit.value};
   // Only an explicit mode change clears fields. Preserve server error values on init.
   taxMode.addEventListener('change',()=>{
    if(taxMode.value==='tanpa_pajak'){
     cachedTax={version:taxVersion.value,credit:taxCredit.value};taxVersion.value='';taxCredit.value='';
    }else{
     if(!taxVersion.value)taxVersion.value=cachedTax.version;
     if(!taxCredit.value)taxCredit.value=cachedTax.credit;
    }
   });
   row.addEventListener('change',()=>{meta.cash=control(row,'akun_kas').value||meta.cash;meta.due=control(row,'jatuh_tempo').value||meta.due;write();show();});show();
  });
  later.addEventListener('change',()=>{ui.later=later.checked;rows.forEach((row,i)=>{if(!ui.rows[i].custom)row._switchPayment(ui.later?'terutang':'langsung');});write();});
  const company=form.elements.namedItem('company').value;
  const recipientBoxes=[...form.querySelectorAll('[data-expense-recipient]')];
  const contactFallback=form.querySelector('.biaya-contact-search');
  const recipientMounts=()=>{
   if(contactFallback)contactFallback.hidden=recipientBoxes.length>0&&recipientBoxes.every(box=>
    box.querySelector(':scope > [data-lajur-choice-root] [role="combobox"]')&&box.querySelector(':scope > select.lajur-native-choice'));
  };
  const recipientObserver=new MutationObserver(recipientMounts);
  recipientObserver.observe(form,{childList:true,subtree:true});
  for(const box of recipientBoxes){
   const select=box.querySelector('select'),cache=new Map([...select.options].filter(option=>option.value).map(option=>[option.value,{value:option.value,label:option.textContent}]));
   box.lajurChoicePort={
    load:async(q,page,signal)=>{
     const params=new URLSearchParams({company,q,page:String(page)});if(select.value)params.set('selected',select.value);
     const response=await fetch('/biaya/dokumen/pilihan-penerima?'+params,{credentials:'same-origin',cache:'no-store',redirect:'error',signal});
     const data=await response.json();if(!response.ok)throw Object.assign(new Error(data.error||data.detail||'Pilihan penerima belum dapat dimuat.'),{status:response.status});
     if(signal.aborted||!form.isConnected)throw new DOMException('Lookup cancelled','AbortError');
     if(data.selected_extra)cache.set(data.selected_extra.value,data.selected_extra);
     for(const item of data.items||[])cache.set(item.value,item);
     return data;
    },
    selected:()=>select.value?(cache.get(select.value)||{value:select.value,label:select.selectedOptions[0]?.textContent||select.value}):null,
    commit:item=>{if(item){cache.set(item.value,item);if(![...select.options].some(option=>option.value===item.value))select.append(new Option(item.label,item.value));}select.value=item?.value||'';},
    context:()=>company
   };
   box.dataset.lajurChoiceReady='1';
  }
  recipientMounts();
  const requestTimeout=15000;
  async function preview(){
   if(!form.isConnected||submitting)return;
   clearTimeout(timer);controller?.abort();const own=++seq,sent=body(),requestController=new AbortController();controller=requestController;
   let timedOut=false;const deadline=setTimeout(()=>{timedOut=true;requestController.abort();},requestTimeout);
   try{
    const response=await fetch(form.action+'/pratinjau',{method:'POST',credentials:'same-origin',redirect:'error',headers:{'Content-Type':'application/x-www-form-urlencoded','Accept':'application/json'},body:sent,signal:requestController.signal});
    if(own!==seq||!form.isConnected||submitting||body()!==sent||requestController.signal.aborted)return;
    if(response.status===409&&response.headers.get('X-Lajur-Recovery')==='document'){
     const data=await response.json();if(own!==seq||!form.isConnected||submitting||body()!==sent||requestController.signal.aborted)return;
     if(data.company!==company||data.state!=='blocked')throw new Error('invalid-recovery');
     const destination=new URL(data.href,location.href);if(destination.origin!==location.origin||!/^\/biaya\/dokumen\/[0-9a-f-]{36}$/.test(destination.pathname)||destination.search||destination.hash)throw new Error('invalid-destination');
     mark(data.message);const link=document.createElement('a');link.href=destination.href;link.textContent='Buka detail versi terbaru';summary.append(link);return;
    }
    if([401,403,409].includes(response.status)){
     mark(response.status===401?'Sesi berakhir. Masuk kembali sebelum melanjutkan.':'Akses atau perusahaan telah berubah. Buka kembali Biaya sebelum melanjutkan.');
     const link=document.createElement('a');link.href=response.status===401?'/login':'/biaya';link.textContent=response.status===401?'Masuk kembali':'Buka kembali Biaya';summary.append(link);return;
    }
    const data=await response.json();
    if(own!==seq||!form.isConnected||submitting||body()!==sent||requestController.signal.aborted)return;
    if(!response.ok&&data.company===undefined){mark(typeof data.detail==='string'?data.detail:'Periksa isian. Ringkasan belum tersedia.');return;}
    if(data.company!==company){mark('Perusahaan tidak sesuai. Buka kembali Biaya sebelum melanjutkan.');return;}
    if(response.ok&&data.state==='valid'){
     summary.innerHTML=data.html;details.replaceChildren();
     const breakdown=summary.querySelector(':scope > details');if(breakdown)details.append(breakdown);
     status.textContent=data.message||'Ringkasan sesuai isian saat ini.';validBody=sent;save.disabled=data.can_save===false;
    }else{mark(data.message||'Periksa isian. Ringkasan belum tersedia.');}
   }catch(error){
    if(own!==seq||submitting||!form.isConnected||(error.name==='AbortError'&&!timedOut))return;
    mark(timedOut?'Perhitungan terlalu lama. Isian Anda tetap tersedia; pilih Hitung lagi.':'Ringkasan belum dapat dimuat. Coba hitung lagi.');retry.hidden=false;
   }finally{clearTimeout(deadline);}
  }
  form.addEventListener('input',()=>invalidate());form.addEventListener('change',()=>invalidate());
  form.querySelector('[data-preview-retry]').addEventListener('click',()=>{seq++;mark('Ringkasan sedang dihitung…');preview();});
  form.addEventListener('keydown',event=>{
   if(event.key!=='Enter'||event.isComposing||event.target.tagName!=='INPUT'||event.target.type==='checkbox')return;
   event.preventDefault();
   if(event.target.name==='q')form.requestSubmit(form.querySelector('button[value="cari"]'));
   // Enter completes an input; only the explicit Save button may post finances.
  });
  const readonlyAction=value=>['cari','tambah','periksa'].includes(value)||/^(salin|hapus):[1-9][0-9]?$/.test(value);
  async function refreshEditor(action){
   const fullBody=()=>new URLSearchParams(new FormData(form)).toString();
   const sent=fullBody(),post=new URLSearchParams(sent);post.set('aksi',action);
   const source=(form.elements.namedItem('salinan_dari')?.value||''),region=form.closest('.biaya-editor-region'),actionStatus=region.querySelector('[data-form-action-status]');
   const searchOpen=!!form.querySelector('.biaya-contact-search[open]');
   submitting=true;seq++;clearTimeout(timer);controller?.abort();
   const own=++actionSeq;actionController?.abort();const requestController=new AbortController();actionController=requestController;
   let timedOut=false;const deadline=setTimeout(()=>{timedOut=true;requestController.abort();},requestTimeout);
   const buttons=[...form.querySelectorAll('button')].map(button=>[button,button.disabled]);pendingButtons=buttons;
   buttons.forEach(([button])=>button.disabled=true);region.setAttribute('aria-busy','true');
   actionStatus.hidden=false;actionStatus.textContent='Memperbarui formulir…';let replaced=false,recovery=false;
   try{
    const response=await fetch(form.action,{method:'POST',credentials:'same-origin',redirect:'error',headers:{'Content-Type':'application/x-www-form-urlencoded','Accept':'text/html'},body:post.toString(),signal:requestController.signal});
    if(own!==actionSeq||!form.isConnected||requestController.signal.aborted)return;
    const documentRecovery=response.status===409&&response.headers.get('X-Lajur-Recovery')==='document';
    if([401,403,409].includes(response.status)&&!documentRecovery){
     recovery=true;actionStatus.hidden=true;mark(response.status===401?'Sesi berakhir. Masuk kembali sebelum melanjutkan.':'Akses atau perusahaan telah berubah. Buka kembali Biaya.');
     const link=document.createElement('a');link.href=response.status===401?'/login':'/biaya';link.textContent=response.status===401?'Masuk kembali':'Buka kembali Biaya';summary.append(link);return;
    }
    if((![200,422].includes(response.status)&&!documentRecovery)||new URL(response.url).href!==form.action||!response.headers.get('content-type')?.includes('text/html'))throw new Error('invalid-response');
    const html=await response.text();
    if(own!==actionSeq||!form.isConnected||requestController.signal.aborted)return;
    if(fullBody()!==sent){actionStatus.textContent='Isian berubah saat formulir dimuat. Perubahan Anda dipertahankan; ulangi aksi bila perlu.';return;}
    const parsed=new DOMParser().parseFromString(html,'text/html'),editors=parsed.querySelectorAll('form.biaya-editor');
    if(editors.length!==1)throw new Error('invalid-editor');
    const next=editors[0],surface=next.closest('.biaya-editor-region');
    if(!surface||new URL(next.getAttribute('action'),location.href).href!==form.action||
       next.elements.namedItem('company')?.value!==company||(next.elements.namedItem('salinan_dari')?.value||'')!==source||
       next.elements.namedItem('request_key')?.value!==form.elements.namedItem('request_key').value||
       next.elements.namedItem('revisi')?.value!==form.elements.namedItem('revisi').value)throw new Error('invalid-context');
    // Only trusted initializer code already loaded on this page runs. Parsed scripts remain inert and are removed.
    surface.querySelectorAll('script').forEach(script=>script.remove());
    if(searchOpen)next.querySelector('.biaya-contact-search').open=true;
    // Capture at replacement time: preserve any scrolling done while waiting.
    const active=document.activeElement,ancestors=[];
    for(let node=region.parentElement;node;node=node.parentElement)ancestors.push([node,node.scrollLeft,node.scrollTop]);
    const viewport=[window.scrollX,window.scrollY],name=active?.name,id=active?.id;
    const selection=active&&typeof active.selectionStart==='number'?[active.selectionStart,active.selectionEnd,active.selectionDirection]:null;
    const focusOwned=active===document.body||region.contains(active);
    form._biayaDispose();region.replaceWith(surface);replaced=true;init(next);
    if(focusOwned){
     const same=id?[...next.querySelectorAll('[id]')].find(node=>node.id===id):null;
     const byName=name?[...next.elements].find(node=>node.name===name&&(active.tagName!=='BUTTON'||node.value===active.value)):null;
     const focus=surface.querySelector('[autofocus]')||(action==='cari'?next.querySelector('[name="q"]'):null)||same||byName;
     focus?.focus({preventScroll:true});
     if(selection&&focus===byName&&typeof focus.setSelectionRange==='function')focus.setSelectionRange(...selection);
    }
    for(const[node,left,top]of ancestors){node.scrollLeft=left;node.scrollTop=top;}
    window.scrollTo(...viewport);
   }catch(error){
    if((error.name!=='AbortError'||timedOut)&&own===actionSeq&&form.isConnected){actionStatus.hidden=false;actionStatus.textContent=timedOut?'Pembaruan formulir terlalu lama. Isian Anda tetap tersedia; ulangi aksi yang dipilih.':'Formulir belum dapat diperbarui. Isian Anda tetap tersedia; coba aksi lagi.';}
   }finally{
    clearTimeout(deadline);
    if(!replaced&&form.isConnected&&own===actionSeq){
     submitting=false;region.removeAttribute('aria-busy');buttons.forEach(([button,disabled])=>button.disabled=disabled);pendingButtons=null;
     if(!recovery)invalidate(true);else save.disabled=true;
    }
   }
  }
  form.addEventListener('submit',event=>{
   if(submitting){event.preventDefault();return;}
   if(form.dataset.inlineActions==='1'&&readonlyAction(event.submitter?.value)){event.preventDefault();refreshEditor(event.submitter.value);return;}
   if(event.submitter===save&&validBody!==body()){event.preventDefault();invalidate();return;}
   submitting=true;seq++;clearTimeout(timer);controller?.abort();
   // Keep submitter enabled and named until native form entry-list construction.
   event.submitter?.setAttribute('aria-disabled','true');
  });
  const leave=()=>{seq++;actionSeq++;clearTimeout(timer);controller?.abort();actionController?.abort();};
  const restore=event=>{if(event.persisted&&form.isConnected){submitting=false;pendingButtons?.forEach(([button,disabled])=>button.disabled=disabled);pendingButtons=null;form.closest('.biaya-editor-region').removeAttribute('aria-busy');form.closest('.biaya-editor-region').querySelector('[data-form-action-status]').hidden=true;form.querySelectorAll('[aria-disabled]').forEach(e=>e.removeAttribute('aria-disabled'));invalidate(true);}};
  form.closest('.biaya-editor-region').addEventListener('click',event=>{const link=event.target.closest('a[href]');if(link&&!event.ctrlKey&&!event.metaKey&&!event.shiftKey&&event.button===0&&link.target!=='_blank')leave();});
  window.addEventListener('pagehide',leave);window.addEventListener('pageshow',restore);
  form._biayaDispose=()=>{leave();recipientObserver.disconnect();window.removeEventListener('pagehide',leave);window.removeEventListener('pageshow',restore);};
  invalidate(true);
 }
 document.querySelectorAll('.biaya-editor').forEach(init);
})();
</script>'''
