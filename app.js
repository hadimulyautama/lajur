(function () {
  'use strict';
  const $=id=>document.getElementById(id), form=$('draft-form'), message=$('message');
  let store, selected=null;
  function say(text, error) { message.textContent=text;message.className=error?'message error':'message'; }
  function money(value) { return 'Rp'+new Intl.NumberFormat('id-ID').format(value); }
  function company() { return $('company').value; }
  function totals() {
    const debit=Number(form.elements.debit1.value||0)+Number(form.elements.debit2.value||0);
    const credit=Number(form.elements.credit1.value||0)+Number(form.elements.credit2.value||0);
    $('totals').textContent='Debit '+money(debit)+' · Kredit '+money(credit);
    $('balance').textContent=debit===credit && debit>0?'Seimbang':'Belum seimbang';
  }
  function clear() {
    selected=null;form.reset();form.elements.date.value=new Date().toISOString().slice(0,10);
    $('reference').textContent='DRAF BARU';$('form-title').textContent='Buat draf';$('state').textContent='Belum disimpan';
    $('archive').hidden=true;$('restore').hidden=true;$('save').disabled=false;
    Array.from(form.elements).forEach(el=>{if(el.tagName==='INPUT'||el.tagName==='SELECT')el.disabled=false;});totals();
  }
  function show(row) {
    selected=row;form.elements.date.value=row.date;form.elements.description.value=row.description;
    row.lines.forEach((line,index)=>{const n=index+1;form.elements['account'+n].value=line.account;
      form.elements['debit'+n].value=line.debit;form.elements['credit'+n].value=line.credit;});
    $('reference').textContent=row.id;$('form-title').textContent='Rincian draf';
    $('state').textContent=row.archived?'Diarsipkan':'Aktif · revisi '+row.revision;
    $('archive').hidden=row.archived;$('restore').hidden=!row.archived;$('save').disabled=row.archived;
    Array.from(form.elements).forEach(el=>{if(el.tagName==='INPUT'||el.tagName==='SELECT')el.disabled=row.archived;});totals();
  }
  function list() {
    const target=$('draft-list');target.replaceChildren();const rows=store.list(company());$('empty').hidden=rows.length!==0;
    rows.slice().reverse().forEach(row=>{
      const li=document.createElement('li'),button=document.createElement('button'),title=document.createElement('strong'),meta=document.createElement('span');
      button.type='button';button.className='draft-item';title.textContent=row.description||'Draf tanpa keterangan';
      meta.textContent=row.id+' · '+(row.archived?'Arsip':'Aktif')+' · revisi '+row.revision;
      button.append(title,meta);button.addEventListener('click',()=>{show(store.get(row.id,company()));say('');$('form-title').focus();});
      li.append(button);target.append(li);
    });
  }
  try { store=LajurDemo.open(window.sessionStorage); }
  catch (error) { say('Penyimpanan sesi tidak tersedia. Aktifkan penyimpanan browser untuk mencoba.',true);form.querySelectorAll('input, select, button').forEach(x=>x.disabled=true);$('new').disabled=true;return; }
  $('form-title').tabIndex=-1;clear();list();
  $('new').addEventListener('click',()=>{clear();say('');form.elements.description.focus();});
  $('cancel').addEventListener('click',()=>{if(selected)show(store.get(selected.id,company()));else clear();say('Perubahan yang belum disimpan dibatalkan.');});
  $('company').addEventListener('change',()=>{clear();list();say('Menampilkan draf '+company()+'.');});
  form.addEventListener('input',totals);
  form.addEventListener('submit',event=>{
    event.preventDefault();
    try {
      const value={company:company(),date:form.elements.date.value,description:form.elements.description.value,
        lines:[1,2].map(n=>({account:form.elements['account'+n].value,debit:form.elements['debit'+n].value,credit:form.elements['credit'+n].value}))};
      const row=store.save(value,selected&&selected.id,selected&&selected.revision);show(row);list();say('Draf '+row.id+' tersimpan di sesi tab ini.');
    } catch(error) { say(error.message||'Draf tidak dapat disimpan.',true); }
  });
  $('archive').addEventListener('click',()=>{if(!selected)return;$('confirm-text').textContent='Draf '+selected.id+' akan dipindahkan ke arsip dan dapat dipulihkan. Jurnal dan saldo tidak berubah.';$('confirm').returnValue='';$('confirm').showModal();});
  $('confirm').addEventListener('close',()=>{
    if($('confirm').returnValue!=='archive'||!selected)return;
    try{const row=store.archive(selected.id,company(),selected.revision);show(row);list();say('Draf '+row.id+' dipindahkan ke arsip.');}
    catch(error){say(error.message||'Draf tidak dapat diarsipkan.',true);}
  });
  $('restore').addEventListener('click',()=>{
    if(!selected)return;
    try{const row=store.restore(selected.id,company(),selected.revision);show(row);list();say('Draf '+row.id+' dipulihkan.');}
    catch(error){say(error.message||'Draf tidak dapat dipulihkan.',true);}
  });
}());
