"""Progressive enhancement: ephemeral payment defaults and read-only live preview."""
FORM_BEHAVIOR = r'''<style>
.biaya-editor [hidden]{display:none!important}.biaya-editor .form-grid>*{min-width:0}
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
 document.querySelectorAll('.biaya-editor').forEach(form=>{
  if(form.closest('#page-scaffold')||form.dataset.ready)return;form.dataset.ready='1';
  const summary=form.querySelector('[data-inline-preview]'),status=form.querySelector('[data-preview-status]'),save=form.querySelector('[data-save-direct]');
  const context=form.elements.namedItem('ui_pembayaran');let ui=JSON.parse(context.value);
  const later=form.querySelector('[data-bayar-nanti]'),rows=[...form.querySelectorAll('.biaya-item')];
  form.querySelectorAll('.biaya-js-only:not([data-preview-retry])').forEach(e=>e.hidden=false);later.checked=ui.later;
  let seq=0,timer=null,controller=null,submitting=false,validBody=null,observedBody=null;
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
   const meta=ui.rows[i],custom=row.querySelector('[data-item-custom]');custom.checked=meta.custom;
   const mode=control(row,'mode_bayar');
   const show=()=>{
    const cash=mode.value==='langsung',tax=control(row,'mode_pajak').value!=='tanpa_pajak';
    mode.closest('.biaya-field').hidden=!meta.custom;
    row.querySelector('[data-item-payment-note]').textContent=(meta.custom?'Khusus item ini: ':'Mengikuti dokumen: ')+(cash?'Bayar sekarang':'Bayar Nanti');
    [['akun_kas',cash],['jatuh_tempo',!cash],['versi_pajak',tax],['kredit_ppn',tax]].forEach(([name,relevant])=>{
     const field=control(row,name);(field.closest('.biaya-field')||field.closest('label')).hidden=!relevant&&!field.value;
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
   row.addEventListener('change',()=>{meta.cash=control(row,'akun_kas').value||meta.cash;meta.due=control(row,'jatuh_tempo').value||meta.due;write();show();});show();
  });
  later.addEventListener('change',()=>{ui.later=later.checked;rows.forEach((row,i)=>{if(!ui.rows[i].custom)row._switchPayment(ui.later?'terutang':'langsung');});write();});
  const company=form.elements.namedItem('company').value;
  async function preview(){
   clearTimeout(timer);controller?.abort();const own=++seq,sent=body();controller=new AbortController();
   try{
    const response=await fetch(form.action+'/pratinjau',{method:'POST',credentials:'same-origin',redirect:'error',headers:{'Content-Type':'application/x-www-form-urlencoded','Accept':'application/json'},body:sent,signal:controller.signal});
    if(own!==seq||!form.isConnected||submitting||body()!==sent)return;
    if([401,403,409].includes(response.status)){
     mark(response.status===401?'Sesi berakhir. Masuk kembali sebelum melanjutkan.':'Akses atau perusahaan telah berubah. Buka kembali Biaya sebelum melanjutkan.');
     const link=document.createElement('a');link.href=response.status===401?'/login':'/biaya';link.textContent=response.status===401?'Masuk kembali':'Buka kembali Biaya';summary.append(link);return;
    }
    const data=await response.json();
    if(own!==seq||!form.isConnected||submitting||body()!==sent)return;
    if(data.company!==company){mark('Perusahaan tidak sesuai. Buka kembali Biaya sebelum melanjutkan.');return;}
    if(response.ok&&data.state==='valid'){
     summary.innerHTML=data.html;details.replaceChildren();
     const breakdown=summary.querySelector(':scope > details');if(breakdown)details.append(breakdown);
     status.textContent='Ringkasan sesuai isian saat ini.';validBody=sent;save.disabled=false;
    }else{mark(data.message||'Periksa isian. Ringkasan belum tersedia.');}
   }catch(error){if(error.name==='AbortError'||own!==seq||submitting)return;mark('Ringkasan belum dapat dimuat. Coba hitung lagi.');retry.hidden=false;}
  }
  form.addEventListener('input',()=>invalidate());form.addEventListener('change',()=>invalidate());
  form.querySelector('[data-preview-retry]').addEventListener('click',()=>{seq++;mark('Ringkasan sedang dihitung…');preview();});
  form.addEventListener('keydown',event=>{
   if(event.key!=='Enter'||event.isComposing||event.target.tagName!=='INPUT'||event.target.type==='checkbox')return;
   event.preventDefault();
   if(event.target.name==='q')form.requestSubmit(form.querySelector('button[value="cari"]'));
   else if(!save.disabled)form.requestSubmit(save);
  });
  form.addEventListener('submit',event=>{
   if(submitting){event.preventDefault();return;}
   if(event.submitter?.value==='simpan_langsung'&&validBody!==body()){event.preventDefault();invalidate();return;}
   submitting=true;seq++;clearTimeout(timer);controller?.abort();
   // Keep submitter enabled and named until native form entry-list construction.
   event.submitter?.setAttribute('aria-disabled','true');
  });
  window.addEventListener('pagehide',()=>{seq++;clearTimeout(timer);controller?.abort();});
  window.addEventListener('pageshow',event=>{if(event.persisted){submitting=false;form.querySelectorAll('[aria-disabled]').forEach(e=>e.removeAttribute('aria-disabled'));invalidate(true);}});
  invalidate(true);
 });
})();
</script>'''
