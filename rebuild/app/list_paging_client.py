"""Progressive mobile list loading; desktop/native GET remains the fallback."""
SCRIPT=r"""<script>
(()=>{
 const main=document.getElementById('main-content');if(!main)return;
 const narrow=matchMedia('(max-width:760px)'),scope={company:main.dataset.company,actor:main.dataset.actor};
 const states=new Set();let generation=0,scrolled=false,active=null;
 const visibleFooter=f=>!f.closest('#page-scaffold');
 function items(footer){
  // Resolve a sibling list only. Never walk back into an unrelated editor,
  // document's item table, hidden scaffold or arbitrary enclosing page.
  for(let node=footer.previousElementSibling,steps=0;node&&steps<4;node=node.previousElementSibling,steps++){
   if(node.matches('form,[data-list-paging],h1,h2,h3,details'))return null;
   if(node.matches('ol,ul,[data-list-items]'))return {node,kind:node.tagName};
   if(node.matches('table'))return node.tBodies.length===1?{node:node.tBodies[0],kind:'TBODY'}:null;
   if(node.matches('.table-wrap,section')){
    const primary=node.querySelector('table[data-list-primary]');if(primary?.tBodies.length===1)return {node:primary.tBodies[0],kind:'TBODY'};
    const tables=node.querySelectorAll('table');
    if(tables.length===1&&tables[0].tBodies.length===1)return {node:tables[0].tBodies[0],kind:'TBODY'};
    const lists=node.querySelectorAll(':scope > ul,:scope > ol,:scope > [data-list-items]');
    if(lists.length===1)return {node:lists[0],kind:lists[0].tagName};
    return null;
   }
  }
  return null;
 }
 const realRows=target=>[...target.children].filter(row=>!row.matches('script,template,[data-list-decoration]')&&!(row.tagName==='TR'&&row.cells.length===1&&row.cells[0].colSpan>1));
 function next(footer){return [...footer.querySelectorAll('nav a')].find(a=>a.textContent.trim()==='Berikutnya')?.href||null;}
 function allowed(footer,url){
  const target=new URL(url,location.href),current=new URL(location.href),key=footer.dataset.listKey;
  const n=Number(footer.dataset.listPage),limit=Number(footer.dataset.listSize);
  if(target.origin!==current.origin||target.pathname!==footer.dataset.listPath||target.pathname!==current.pathname)return false;
  if(target.searchParams.get('per_page')!==String(limit)||target.searchParams.get(key)!==String(n+1))return false;
  const normalize=pairs=>[...pairs].filter(([k])=>k!==key&&k!=='page'&&!k.endsWith('_page')).sort().map(x=>JSON.stringify(x)).join('|');
  return normalize(target.searchParams)===normalize(new FormData(footer.querySelector('form')));
 }
 function stop(){generation++;for(const s of states){s.controller?.abort();s.busy=false;}active=null;}
 document.addEventListener('submit',stop,true);addEventListener('pagehide',stop);
 document.addEventListener('change',event=>{const select=event.target;if(select.matches('.list-paging select[name=per_page]'))select.form.requestSubmit()});
 const observer='IntersectionObserver'in window?new IntersectionObserver(entries=>{for(const e of entries){const s=[...states].find(s=>s.footer===e.target);if(s)s.near=e.isIntersecting;}pump();},{rootMargin:'0px 0px 180px 0px'}):null;
 document.addEventListener('scroll',event=>{if((event.target.scrollTop||scrollY)>4){scrolled=true;pump();}},{capture:true,passive:true});
 narrow.addEventListener('change',()=>{stop();for(const s of states){s.busy=false;s.blocked=false;s.button.disabled=false;s.button.textContent=next(s.footer)?'Muat lagi':'Semua baris sudah ditampilkan';s.status.textContent=s.loaded+' baris ditampilkan';}pump();});
 function pump(){if(!narrow.matches||!scrolled||active)return;for(const s of states)if(s.near&&!s.busy&&!s.blocked&&next(s.footer)){load(s);return;}}
 async function load(s){
  if(s.busy||active||!narrow.matches)return;
  const url=next(s.footer);if(!url)return;
  if(!allowed(s.footer,url)){s.blocked=true;s.status.textContent='Daftar berubah. Buka ulang halaman.';return;}
  const token=generation,controller=new AbortController();let timedOut=false;const timer=setTimeout(()=>{timedOut=true;controller.abort();},15000);s.controller=controller;s.busy=true;s.blocked=false;active=s;s.button.disabled=true;s.button.textContent='Memuat…';s.footer.setAttribute('aria-busy','true');
  const oldPage=Number(s.footer.dataset.listPage),key=s.footer.dataset.listKey;
  try{
   const response=await fetch(url,{method:'GET',credentials:'same-origin',cache:'no-store',signal:controller.signal,headers:{Accept:'text/html'}});
   if(!response.ok)throw Error('load');
   const text=await response.text();if(token!==generation||controller.signal.aborted||!narrow.matches)return;
   const doc=new DOMParser().parseFromString(text,'text/html'),freshMain=doc.getElementById('main-content');
   if(!freshMain||freshMain.dataset.company!==scope.company||freshMain.dataset.actor!==scope.actor)throw Error('context');
   const footers=[...freshMain.querySelectorAll('[data-list-paging]')].filter(f=>visibleFooter(f)&&f.dataset.listKey===key&&f.dataset.listPath===s.footer.dataset.listPath);
   if(footers.length!==1)throw Error('shape');
   const fresh=footers[0],source=items(fresh);
   if(!source||source.kind!==s.kind||Number(fresh.dataset.listPage)!==oldPage+1||fresh.dataset.listSize!==s.footer.dataset.listSize)throw Error('shape');
   const rows=realRows(source.node);for(const row of rows){row.dataset.navigationListPage=fresh.dataset.listPage;row.dataset.navigationListKey=key;}if(rows.length>Number(s.footer.dataset.listSize))throw Error('shape');
   // Transaction adapters carry immutable keys; deduplicate before counting or
   // appending, while retaining the source page metadata for Back navigation.
   let acceptedRows=rows;
   if(s.items.closest('table[data-transaction-list],table[data-record-list],[data-record-items]')){
    const seen=new Set(realRows(s.items).map(row=>row.dataset.rowKey).filter(Boolean));
    acceptedRows=rows.filter(row=>{const id=row.dataset.rowKey;if(!id)return true;if(seen.has(id))return false;seen.add(id);return true;});
   }
   const fragment=document.createDocumentFragment();for(const row of source.node.children){if(row.matches('[data-list-decoration]')||acceptedRows.includes(row))fragment.append(document.importNode(row,true));}
   if(token!==generation||main.dataset.company!==scope.company||main.dataset.actor!==scope.actor)return;
   s.items.append(fragment);s.loaded+=acceptedRows.length;
   const keepFocus=document.activeElement===s.button;
   s.footer.innerHTML=fresh.innerHTML;s.footer.dataset.listPage=fresh.dataset.listPage;
   if(s.previous)s.footer.append(s.previous);
   s.status=s.footer.querySelector('[role=status]');s.status.textContent=s.loaded+' baris ditampilkan';
   s.button=document.createElement('button');s.button.type='button';s.button.className='list-more';s.button.addEventListener('click',()=>load(s));s.footer.append(s.button);
   s.button.textContent=next(s.footer)?'Muat lagi':'Semua baris sudah ditampilkan';s.button.disabled=!next(s.footer);if(keepFocus){const focus=s.button.disabled?s.status:s.button;focus.tabIndex=0;focus.focus({preventScroll:true});}
   s.near=false;if(observer){observer.unobserve(s.footer);observer.observe(s.footer);}
   document.dispatchEvent(new CustomEvent('lajur:tables-updated'));
  }catch(error){if((timedOut||!controller.signal.aborted)&&token===generation){s.blocked=true;s.status.textContent='Baris berikutnya belum dapat dimuat. Baris yang sudah tampil tetap ada.';s.button.textContent='Coba muat lagi';s.button.disabled=false;}}
  finally{clearTimeout(timer);if(token===generation){s.busy=false;s.footer.removeAttribute('aria-busy');}if(active===s)active=null;pump();}
 }
 for(const footer of main.querySelectorAll('[data-list-paging]')){
  if(!visibleFooter(footer))continue;
  const target=items(footer);if(!target)continue;
  const button=document.createElement('button');button.type='button';button.className='list-more';button.textContent=next(footer)?'Muat lagi':'Semua baris sudah ditampilkan';button.disabled=!next(footer);
  for(const row of realRows(target.node)){row.dataset.navigationListPage=footer.dataset.listPage;row.dataset.navigationListKey=footer.dataset.listKey;}
  // Keep access to earlier server pages when Back restores a later page.
  // Only the initial Previous belongs before this accumulated window.
  const previous=Number(footer.dataset.listPage)>1?[...footer.querySelectorAll('nav a')].find(a=>a.textContent.trim()==='Sebelumnya')?.cloneNode(true):null;
  if(previous){previous.classList.add('list-previous');footer.append(previous);}
  const state={footer,items:target.node,kind:target.kind,button,previous,status:footer.querySelector('[role=status]'),loaded:realRows(target.node).length,busy:false,blocked:false,near:false,controller:null};
  button.addEventListener('click',()=>load(state));footer.append(button);footer.dataset.infiniteReady='1';states.add(state);observer?.observe(footer);
 }
})();</script>"""
