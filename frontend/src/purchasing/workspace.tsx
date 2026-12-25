import {useLayoutEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {flushSync} from 'react-dom';
import {AssetDocumentsRoot,PurchaseDocumentsRoot} from '../purchase-documents/App';
import {ReceivingRoot} from '../receiving/App';
import {PurchasingRoot} from './App';
import {active} from './workspace-router';

type Family='assets'|'documents'|'receiving'|'purchasing';
const BASE:Record<Family,string>={assets:'/pembelian-aset',documents:'/pembelian',receiving:'/pembelian/penerimaan',purchasing:'/pembelian/penyelesaian'};
const NODE:Record<Family,string>={assets:'lajur-asset-purchases',documents:'lajur-purchase-documents',receiving:'lajur-receiving',purchasing:'lajur-purchasing'};
const ROOT:Record<Family,()=>React.JSX.Element>={assets:AssetDocumentsRoot,documents:PurchaseDocumentsRoot,receiving:ReceivingRoot,purchasing:PurchasingRoot};
const LISTS=new Set(['/pembelian','/pembelian-aset','/pembelian/penerimaan',...['','/tagihan','/retur','/refund','/uangsupplier'].map(path=>BASE.purchasing+path)]);
const clean=(pathname:string)=>pathname.replace(/\/$/,'');
export function familyOf(pathname:string):Family|null{
 const path=clean(pathname);
 if(path===BASE.documents)return 'documents';
 // Asset documents and forms are still separate pages; only the list lives here.
 if(path===BASE.assets)return 'assets';
 return (['receiving','purchasing'] as const).find(family=>path===BASE[family]||path.startsWith(BASE[family]+'/'))??null;
}
/** Only lists switch in place. Forms and details keep a real navigation, so the
 * browser prompt for unsaved input and every recovery rule still apply. */
const isList=(pathname:string)=>LISTS.has(clean(pathname));

/** The server shell stays mounted; a tab replaces only the list below it. */
export function PurchaseWorkspaces({node,initial}:{node:HTMLElement;initial:Family}){
 const[family,setFamily]=useState(initial);
 useLayoutEffect(()=>{
  const shell=document.querySelector<HTMLElement>('[data-purchase-shell]');
  const show=(next:Family)=>{
   node.id=NODE[next];
   const invoices=shell?.querySelector('[data-purchase-stage="tagihan"]')?.getAttribute('href')??'';
   if(next==='receiving')node.dataset.settlements=familyOf(invoices)==='purchasing'?'1':'0';
   for(const[selector,asset]of[['[data-purchase-navigation]',false],['[data-asset-navigation]',true]]as const){const nav=shell?.querySelector<HTMLElement>(selector);if(nav)nav.hidden=asset!==(next==='assets');}
   for(const link of shell?.querySelectorAll<HTMLAnchorElement>('.purchase-sections a')??[]){if((familyOf(link.pathname)==='assets')===(next==='assets'))link.setAttribute('aria-current','page');else link.removeAttribute('aria-current');}
   flushSync(()=>setFamily(next));
  };
  const click=(event:MouseEvent)=>{
   if(event.defaultPrevented||event.button||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey||!(event.target instanceof Element))return;
   const link=event.target.closest<HTMLAnchorElement>('a[data-purchase-stage],a[data-asset-stage],.purchase-sections a');
   if(!link||link.target||link.origin!==location.origin||link.href===location.href)return;
   const next=familyOf(link.pathname);
   // A shell without the other category's tabs cannot show it in place.
   const missing=next&&(next==='assets')!==(family==='assets')&&!shell?.querySelector(next==='assets'?'[data-asset-navigation]':'[data-purchase-navigation]');
   if(!next||missing||!isList(link.pathname)||!isList(location.pathname)||!active.router)return;
   event.preventDefault();
   if(next===family)void active.router.navigate((clean(link.pathname).slice(BASE[next].length)||'/')+link.search);
   else{history.pushState(null,'',link.href);show(next);}
   // The next list confirms this state once its access check has completed.
   for(const stage of link.closest('nav')!.querySelectorAll('a')){if(stage===link)stage.setAttribute('aria-current','page');else stage.removeAttribute('aria-current');}
  };
  // Capture runs before the outgoing router sees an address outside its base.
  const pop=()=>{
   const next=familyOf(location.pathname);
   if(!next||next===family)return;
   const current=active.router?.state.location.pathname;
   if(current===undefined||isList(current)&&isList(location.pathname))show(next);
   else location.reload();
  };
  shell?.addEventListener('click',click);window.addEventListener('popstate',pop,true);
  return()=>{shell?.removeEventListener('click',click);window.removeEventListener('popstate',pop,true);};
 },[family,node]);
 const Root=ROOT[family];
 return <Root/>;
}
export function mountPurchaseWorkspace(node:HTMLElement|null){
 const initial=familyOf(location.pathname);
 if(node&&initial)createRoot(node).render(<PurchaseWorkspaces node={node} initial={initial}/>);
}
