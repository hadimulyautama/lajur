"""Inline review lifecycle; responses from earlier edits never enable Save."""
SCRIPT='''<script>(()=>{
 const form=document.querySelector('#invoice-correction');
 if(!form)return;
 const save=form.querySelector('#invoice-save'),check=form.querySelector('#invoice-check');
 const area=form.querySelector('#invoice-impact'),token=form.elements.tinjauan,master=form.elements.master;
 let sequence=0,controller,timer,submitting=false;
 check.hidden=!!token.value;
 function disable(){save.disabled=true;token.value='';master.value='';}
 async function preview(){
  if(submitting)return;
  const current=++sequence;
  controller?.abort();controller=new AbortController();disable();area.textContent='Menghitung perubahan…';
  try{
   const body=new URLSearchParams(new FormData(form));body.set('aksi','periksa');
   const response=await fetch(form.action+'/pratinjau',{method:'POST',body,signal:controller.signal,credentials:'same-origin',headers:{Accept:'application/json'}});
   if(current!==sequence)return;
   const result=await response.json();
   if(current!==sequence)return;
   if(typeof result.html!=='string'||typeof result.tinjauan!=='string'||typeof result.master!=='string'){
    disable();area.textContent='Akses atau layanan berubah. Buka kembali faktur.';check.hidden=false;return;
   }
   area.innerHTML=result.html;token.value=result.tinjauan;master.value=result.master;
   save.disabled=!response.ok||!token.value;check.hidden=!!token.value;
  }catch(error){
   if(error.name==='AbortError')return;
   if(current===sequence){disable();area.textContent='Dampak belum dapat diperiksa. Coba Periksa dampak lagi.';check.hidden=false;}
  }
 }
 for(const input of form.querySelectorAll('input:not([type=hidden]),select')){
  input.addEventListener('input',()=>{
   if(submitting)return;
   ++sequence;controller?.abort();disable();clearTimeout(timer);
   area.textContent='Menunggu isian selesai…';timer=setTimeout(preview,300);
  });
 }
 form.addEventListener('submit',event=>{
  if(submitting){event.preventDefault();return;}
  if(event.submitter?.value==='simpan'&&!token.value){event.preventDefault();return;}
  submitting=true;form.setAttribute('aria-busy','true');save.setAttribute('aria-disabled','true');
  clearTimeout(timer);++sequence;controller?.abort();
  if(event.submitter?.value==='simpan')save.textContent='Menyimpan…';
 });
 window.addEventListener('pagehide',()=>{++sequence;controller?.abort();clearTimeout(timer);disable();});
 window.addEventListener('pageshow',event=>{
  if(event.persisted){
   submitting=false;form.removeAttribute('aria-busy');save.removeAttribute('aria-disabled');save.textContent='Simpan koreksi';preview();
  }
 });
 if(form.dataset.autoReview==='1')preview();
})();</script>'''
