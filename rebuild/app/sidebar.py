"""Shared navigation presentation; business permissions stay in web._page."""
SIDEBAR_STYLE='''
html.nav-modal-open{overscroll-behavior:none}
.sidebar{position:sticky;top:0;align-self:start;height:100vh;height:100dvh;min-height:0;background:#173c30;color:#fff;padding:24px 12px;display:flex;flex-direction:column}
.sidebar .brand{flex:none;font-size:22px;font-weight:750;letter-spacing:-.04em;padding:0 12px 20px}
#main-navigation{display:flex;flex-direction:column;gap:8px;min-height:0;overflow-y:auto;overscroll-behavior-y:contain;padding:6px;scrollbar-gutter:stable}
.sidebar #main-navigation{flex:1}
#main-navigation>*{flex:none}
#main-navigation .nav-title{font-size:11px;text-transform:uppercase;letter-spacing:.12em;color:#b8d1c3;margin:8px 12px 4px}
#main-navigation a,#main-navigation .unavailable{display:flex;align-items:center;min-height:44px;border-radius:9px;padding:10px 12px;color:#ecf5ee;text-decoration:none;overflow-wrap:anywhere}
#main-navigation a:hover,#main-navigation a:focus-visible,#main-navigation a[aria-current=page]{background:#285746}
#main-navigation a[aria-current=page]{box-shadow:inset 3px 0 #b8d9c5;font-weight:750}
#main-navigation a:focus-visible,.navigation-dialog button:focus-visible{outline:3px solid #b8d9c5;outline-offset:3px}
.menu-toggle,.menu-toggle[hidden]{display:none}
.navigation-dialog:not([open]){display:none}
.navigation-dialog{position:fixed;inset:0 auto 0 0;margin:0;border:0;padding:0;width:min(320px,calc(100vw - 44px));max-width:none;height:100vh;height:100dvh;max-height:100vh;max-height:100dvh;background:#173c30;color:#fff;overflow:hidden;box-shadow:8px 0 36px #0c251b33}
.navigation-dialog[open]{display:flex;flex-direction:column}
.navigation-dialog::backdrop{background:rgb(7 24 17 / .58)}
.drawer-header{flex:none;display:flex;gap:8px;align-items:center;justify-content:space-between;padding:16px 18px;border-bottom:1px solid #547264}
.drawer-header h2{margin:0;color:#fff;font-size:19px}
.drawer-header button{min-height:44px;min-width:44px;padding:10px 12px;color:#ecf5ee;background:#285746;border:1px solid #b8d1c3;font-size:14px}
.drawer-navigation{min-height:0;flex:1;display:flex;padding:8px 12px 18px;padding-bottom:max(18px,env(safe-area-inset-bottom));overflow:hidden}
.drawer-navigation #main-navigation{flex:1}
.skip-link{position:fixed;top:10px;left:250px;z-index:1000;padding:12px 16px;border-radius:8px;background:#fff;color:#173c30;transform:translateY(-180%);font-weight:700}
.skip-link:focus{transform:none;outline:3px solid #28754e;outline-offset:2px}
#main-content{min-width:0;scroll-margin-top:12px}
@media(max-width:760px){
 .app{display:block}
 .sidebar{position:static;height:auto;max-height:none;padding:18px 12px}
 .sidebar #main-navigation{overflow:visible;scrollbar-gutter:auto}
 .nav-enhanced .sidebar{display:none}
 .nav-enhanced .menu-toggle:not([hidden]){display:inline-flex;align-items:center;gap:8px;flex:none;min-height:44px}
 .nav-enhanced .topbar{position:sticky;top:0;z-index:20}
 .topbar .company{min-width:0;overflow-wrap:anywhere}
 .skip-link{left:12px}
 #main-content{scroll-margin-top:12px}
 .nav-enhanced #main-content{scroll-margin-top:100vh;scroll-margin-top:100dvh}
}
'''

NAVIGATION_SCRIPT=r'''<script>(()=>{
 const nav=document.getElementById('main-navigation');
 if(!nav)return;
 let path=location.pathname;
 if(path.startsWith('/biaya-terutang')||path==='/kas-bank/biaya')path='/biaya';
 const links=[...nav.querySelectorAll('a[href]')];
 const hasManual=links.some(a=>a.getAttribute('href')==='/jurnal-manual');
 if(path.startsWith('/jurnal/'))path=hasManual?'/jurnal-umum':'/buku-besar';
 if(hasManual&&(path.startsWith('/jurnal-umum/')||path==='/draf'||path.startsWith('/draf/')))path='/jurnal-manual';
 const active=links.filter(a=>path===a.getAttribute('href')||path.startsWith(a.getAttribute('href')+'/'))
  .sort((a,b)=>b.getAttribute('href').length-a.getAttribute('href').length)[0];
 if(active)active.setAttribute('aria-current','page');
 const aside=document.getElementById('sidebar-host'),dialog=document.getElementById('navigation-dialog'),
  drawer=document.getElementById('drawer-navigation'),button=document.getElementById('menu-toggle'),
  closeButton=document.getElementById('menu-close');
 if(!aside||!dialog||!drawer||!button||!closeButton||typeof dialog.showModal!=='function')return;
 const mobile=matchMedia('(max-width:760px)');
 let locked=null,backdropDown=false,enhancementDisabled=false,navigationHadFocus=false;
 // A breakpoint can hide the focused sidebar before resize/change is delivered.
 document.addEventListener('focusin',event=>{navigationHadFocus=nav.contains(event.target)||dialog.contains(event.target)||event.target===button;});
 const bodyProperties=['position','top','left','right','width'];
 const focus=element=>{if(element?.isConnected)element.focus({preventScroll:true});};
 function reveal(element){
  if(!element)return;
  const box=nav.getBoundingClientRect(),item=element.getBoundingClientRect();
  if(item.top<box.top+6)nav.scrollTop-=box.top+6-item.top;
  else if(item.bottom>box.bottom-6)nav.scrollTop+=item.bottom-box.bottom+6;
 }
 function lock(){
  const body=document.body,x=scrollX,y=scrollY,box=body.getBoundingClientRect(),style=getComputedStyle(body);
  locked={x,y,hadStyle:body.hasAttribute('style'),properties:bodyProperties.map(name=>[name,body.style.getPropertyValue(name),body.style.getPropertyPriority(name)])};
  // Keep the actual visual box, including an existing relative offset/margin.
  body.style.position='fixed';body.style.top=(box.top-(parseFloat(style.marginTop)||0))+'px';
  body.style.left=(box.left-(parseFloat(style.marginLeft)||0))+'px';body.style.right='auto';
  body.style.width=box.width+'px';document.documentElement.classList.add('nav-modal-open');
 }
 function finish(returnFocus){
  const previous=locked;locked=null;backdropDown=false;document.documentElement.classList.remove('nav-modal-open');button.setAttribute('aria-expanded','false');
  if(previous){
   for(const[name,value,priority]of previous.properties){if(value)document.body.style.setProperty(name,value,priority);else document.body.style.removeProperty(name);}
   if(!previous.hadStyle&&!document.body.style.length)document.body.removeAttribute('style');
   scrollTo(previous.x,previous.y);
  }
  if(returnFocus&&mobile.matches)focus(button);
  if(previous)scrollTo(previous.x,previous.y);
 }
 function close(returnFocus=true){
  if(dialog.open)dialog.close();
  finish(returnFocus);
 }
 function open(){
  if(enhancementDisabled||!mobile.matches||dialog.open)return;
  focus(button);lock();
  try{
   dialog.showModal();button.setAttribute('aria-expanded','true');
   const destination=active||links[0]||closeButton;focus(destination);reveal(destination);
  }catch(error){
   enhancementDisabled=true;close(false);aside.append(nav);document.documentElement.classList.remove('nav-enhanced');button.hidden=true;
   const destination=active||links[0];if(destination)destination.focus();
  }
 }
 function sync(){
  if(enhancementDisabled){close(false);if(nav.parentElement!==aside)aside.append(nav);return;}
  const hadFocus=nav.contains(document.activeElement)||dialog.contains(document.activeElement)||document.activeElement===button
   ||(document.activeElement===document.body&&navigationHadFocus);
  const wasOpen=dialog.open||!!locked;
  if(mobile.matches){
   if(nav.parentElement!==drawer)drawer.append(nav);
   if(hadFocus&&!dialog.open)focus(button);
  }else{
   const moving=nav.parentElement!==aside;
   if(!moving&&!wasOpen)return;
   close(false);
   if(moving)aside.append(nav);
   // WebKit must resolve the reparented navigation layout before it can focus.
   if(hadFocus||wasOpen){reveal(active||links[0]);focus(active||links[0]);}
   else reveal(active);
  }
 }
 button.hidden=false;document.documentElement.classList.add('nav-enhanced');sync();if(!mobile.matches)reveal(active);
 button.addEventListener('click',open);closeButton.addEventListener('click',()=>close());
 dialog.addEventListener('cancel',event=>{event.preventDefault();close();});
 dialog.addEventListener('close',()=>{if(!dialog.open&&locked)finish(true);});
 const outside=event=>{const r=dialog.getBoundingClientRect();return event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom;};
 dialog.addEventListener('pointerdown',event=>{backdropDown=event.button===0&&event.target===dialog&&outside(event);});
 dialog.addEventListener('pointercancel',()=>{backdropDown=false;});
 dialog.addEventListener('click',event=>{if(backdropDown&&event.target===dialog&&outside(event)){event.preventDefault();event.stopPropagation();close();}backdropDown=false;});
 nav.addEventListener('click',event=>{if(event.target.closest('a[href]')&&dialog.open)close(false);});
 if(mobile.addEventListener)mobile.addEventListener('change',sync);else mobile.addListener(sync);
 let viewportWidth=innerWidth;
 addEventListener('resize',()=>{if(innerWidth!==viewportWidth){viewportWidth=innerWidth;if(dialog.open&&mobile.matches)close();sync();}});
 addEventListener('pagehide',()=>close(false));
 addEventListener('pageshow',event=>{if(event.persisted)sync();});
})();</script>'''
