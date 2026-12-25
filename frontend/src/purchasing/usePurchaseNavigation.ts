import {useLayoutEffect} from 'react';
import {visiblePurchaseStage,type PurchaseStage,type PurchaseFamily,type NavigationIdentity,type DocumentEvidence} from './purchase-stage';
import {usePurchaseShellGuard} from './usePurchaseShellGuard';

/** Enhances the server registry. It neither fetches data nor invents links. */
export function usePurchaseNavigation({family,pathname,identity,evidence,back,blocked=false}:{
  family:PurchaseFamily;pathname:string;identity:NavigationIdentity;
  evidence?:DocumentEvidence;back:string;blocked?:boolean;
}){
  usePurchaseShellGuard(blocked);
  useLayoutEffect(()=>{
    const shell=document.querySelector<HTMLElement>('[data-purchase-shell]');
    if(!shell)return;
    const links=Array.from(shell.querySelectorAll<HTMLAnchorElement>('[data-purchase-stage]'));
    const allowed=new Set(links.map(a=>a.dataset.purchaseStage as PurchaseStage));
    const stage=visiblePurchaseStage(family,pathname,allowed,identity,evidence);
    for(const a of links){if(a.dataset.purchaseStage===stage)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');}
    const current=links.find(a=>a.dataset.purchaseStage===stage);
    const label=current?.childNodes[0]?.textContent?.trim()||'Dokumen';
    const detail=/\/(?:dokumen\/|new\/|baru\/)|^\/[0-9a-f-]{36}/.test(pathname);
    const action=pathname==='/refund'?'Riwayat refund':pathname.endsWith('/ubah')||pathname.endsWith('/edit')?'Ubah dokumen':pathname.endsWith('/hapus')?'Hapus dokumen':pathname.endsWith('/duplikat')?'Duplikat dokumen':pathname.includes('/baru/')||pathname.startsWith('/new/')?'Tambah dokumen':detail?'Detail dokumen':pathname.startsWith('/sumber/')?'Pilih sumber':pathname==='/orders'?'Pilih Pemesanan':'';
    const context=pathname.startsWith('/dp/')?'Uang muka pemasok':pathname.startsWith('/uangsupplier')?'Pembayaran pemasok':label;
    const text=shell.querySelector('[data-purchase-context]');
    if(text)text.textContent=[context,action].filter(Boolean).join(' / ');
    const crumbs=shell.querySelector('#page-breadcrumb');
    const nested=Boolean(action)||pathname.startsWith('/dp/pesanan/')||pathname==='/uangsupplier';
    const target=back==='/pembelian?tab=pemesanan'&&!allowed.has('pemesanan')?'/pembelian':back;
    if(crumbs){
      const items:HTMLLIElement[]=[];
      if(nested){
        const parent=document.createElement('li');
        // The immediate parent is already offered by Back. Keep its breadcrumb
        // label; link only a genuinely different higher ancestor.
        const label=document.createElement(target.split('?')[0]==='/pembelian'?'span':'a');
        if(label instanceof HTMLAnchorElement)label.href='/pembelian';
        label.textContent='Pembelian';parent.append(label);items.push(parent);
      }
      const leaf=document.createElement('li');const span=document.createElement('span');span.setAttribute('aria-current','page');span.textContent=[context,action].filter(Boolean).join(' / ');leaf.append(span);
      crumbs.replaceChildren(...items,leaf);
    }
    const backLink=shell.querySelector<HTMLAnchorElement>('#page-back');
    if(backLink){backLink.setAttribute('href',target);backLink.hidden=!nested;}
    // Native shell and the async workspace can each expose the same Back.
    // Collapse exact duplicate Back controls, retaining cancel/recovery actions.
    const hidden=new Set<HTMLAnchorElement>();
    // The router writes a root without its slash; the shell writes it with one.
    const place=(href:string)=>{const url=new URL(href,window.location.href);return url.pathname.replace(/\/+$/,'')+url.search;};
    const deduplicate=()=>{
      for(const anchor of hidden){if(!anchor.isConnected){hidden.delete(anchor);continue;}}
      if(!backLink||backLink.hidden){for(const anchor of hidden)anchor.hidden=false;hidden.clear();return;}
      for(const anchor of document.querySelectorAll<HTMLAnchorElement>('#lajur-purchasing .back-link,#lajur-receiving .back-link')){
        if(anchor.hidden&&!hidden.has(anchor))continue;
        if(place(anchor.href)!==place(backLink.href)){if(hidden.delete(anchor))anchor.hidden=false;continue;}
        if(document.activeElement===anchor)backLink.focus({preventScroll:true});
        anchor.hidden=true;hidden.add(anchor);
      }
    };
    deduplicate();const observer=new MutationObserver(deduplicate);
    observer.observe(document.getElementById('main-content')??shell,{childList:true,subtree:true});
    if(backLink)observer.observe(backLink,{attributes:true,attributeFilter:['href']});
    return()=>{observer.disconnect();for(const anchor of hidden)anchor.hidden=false;for(const a of links)a.removeAttribute('aria-current');};
  },[family,pathname,identity.actor_id,identity.company_id,evidence?.actor_id,evidence?.company_id,evidence?.document_id,evidence?.kind,back,blocked]);
}
