import {useLayoutEffect} from 'react';
import {visiblePurchaseStage,type PurchaseStage,type NavigationIdentity,type DocumentEvidence} from './purchase-stage';
import {usePurchaseShellGuard} from './usePurchaseShellGuard';

/** Enhances the server registry. It neither fetches data nor invents links. */
export function usePurchaseNavigation({family,pathname,identity,evidence,back,blocked=false}:{
  family:'receiving'|'purchasing';pathname:string;identity:NavigationIdentity;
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
    const action=pathname.endsWith('/ubah')||pathname.endsWith('/edit')?'Ubah dokumen':pathname.endsWith('/hapus')?'Hapus dokumen':pathname.endsWith('/duplikat')?'Duplikat dokumen':pathname.includes('/baru/')||pathname.startsWith('/new/')?'Tambah dokumen':detail?'Detail dokumen':pathname.startsWith('/sumber/')?'Pilih sumber':pathname==='/orders'?'Pilih Pemesanan':'';
    const context=pathname.startsWith('/dp/')?'Uang muka pemasok':label;
    const text=shell.querySelector('[data-purchase-context]');
    if(text)text.textContent=[context,action].filter(Boolean).join(' / ');
    const crumbs=shell.querySelector('#page-breadcrumb');
    if(crumbs){
      const brand=document.createElement('li');brand.className='crumb-brand';brand.textContent='Lajur';
      const parent=document.createElement('li');const anchor=document.createElement('a');anchor.href='/pembelian';anchor.textContent='Pembelian';parent.append(anchor);
      const leaf=document.createElement('li');const span=document.createElement('span');span.setAttribute('aria-current','page');span.textContent=[context,action].filter(Boolean).join(' / ');leaf.append(span);
      crumbs.replaceChildren(brand,parent,leaf);
    }
    const backLink=shell.querySelector<HTMLAnchorElement>('#page-back');
    if(backLink){backLink.setAttribute('href',back==='/pembelian?tab=pemesanan'&&!allowed.has('pemesanan')?'/pembelian':back);backLink.hidden=false;}
    return()=>{for(const a of links)a.removeAttribute('aria-current');};
  },[family,pathname,identity.actor_id,identity.company_id,evidence?.actor_id,evidence?.company_id,evidence?.document_id,evidence?.kind,back,blocked]);
}
