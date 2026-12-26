import {useLayoutEffect} from 'react';
import {visiblePurchaseStage,type PurchaseStage,type PurchaseFamily,type NavigationIdentity,type DocumentEvidence} from './purchase-stage';
import {usePurchaseShellGuard} from './usePurchaseShellGuard';
import type {AssetStage} from './assetContext';

/** Enhances the server registry. It neither fetches data nor invents links. */
export function usePurchaseNavigation({family,pathname,identity,evidence,back,asset,blocked=false}:{
  family:PurchaseFamily;pathname:string;identity:NavigationIdentity;
  evidence?:DocumentEvidence;back:string;blocked?:boolean;
  /** Shared pages only: the asset tab this page belongs to, or null for goods. */
  asset?:AssetStage|null;
}){
  usePurchaseShellGuard(blocked);
  useLayoutEffect(()=>{
    const shell=document.querySelector<HTMLElement>('[data-purchase-shell]');
    if(!shell)return;
    const links=Array.from(shell.querySelectorAll<HTMLAnchorElement>('[data-purchase-stage]'));
    const allowed=new Set(links.map(a=>a.dataset.purchaseStage as PurchaseStage));
    const stage=visiblePurchaseStage(family,pathname,allowed,identity,evidence);
    // Both categories come from the server; without the asset tabs nothing is switched.
    const assets=shell.querySelector<HTMLElement>('[data-asset-navigation]'),inAsset=!!asset&&!!assets;
    const assetLinks=Array.from(assets?.querySelectorAll<HTMLAnchorElement>('[data-asset-stage]')??[]);
    if(asset!==undefined&&assets){
      const goods=shell.querySelector<HTMLElement>('[data-purchase-navigation]');
      assets.hidden=!inAsset;if(goods)goods.hidden=inAsset;
      for(const a of assetLinks){if(inAsset&&a.dataset.assetStage===asset)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');}
      for(const a of shell.querySelectorAll<HTMLAnchorElement>('.purchase-sections a')){if((a.pathname.replace(/\/$/,'')==='/pembelian-aset')===inAsset)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');}
    }
    for(const a of links){if(!inAsset&&a.dataset.purchaseStage===stage)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');}
    const current=inAsset?assetLinks.find(a=>a.dataset.assetStage===asset):links.find(a=>a.dataset.purchaseStage===stage);
    const label=current?.childNodes[0]?.textContent?.trim()||'Dokumen';
    const detail=/\/(?:dokumen\/|new\/|baru\/)|^\/[0-9a-f-]{36}/.test(pathname);
    const action=pathname==='/refund'?'Riwayat refund':pathname.endsWith('/ubah')||pathname.endsWith('/edit')?'Ubah dokumen':pathname.endsWith('/hapus')?'Hapus dokumen':pathname.endsWith('/duplikat')?'Duplikat dokumen':pathname.includes('/baru/')||pathname.startsWith('/new/')?'Tambah dokumen':detail?'Detail dokumen':pathname.startsWith('/sumber/')?'Pilih sumber':pathname==='/orders'?'Pilih Pemesanan':'';
    const context=pathname.startsWith('/dp/')?'Uang muka pemasok':pathname.startsWith('/uangsupplier')?'Pembayaran pemasok':inAsset&&pathname.startsWith('/baru/return/')?'Retur':label;
    const text=shell.querySelector('[data-purchase-context]');
    if(text)text.textContent=[context,action].filter(Boolean).join(' / ');
    const crumbs=shell.querySelector('#page-breadcrumb');
    const fromReport=back.split('?')[0]==='/laporan';
    const nested=Boolean(action)||pathname.startsWith('/dp/pesanan/')||pathname==='/uangsupplier'||fromReport;
    const target=back==='/pembelian?tab=pemesanan'&&!allowed.has('pemesanan')?'/pembelian':back;
    // One level deeper than goods, so the page itself takes a short name.
    const leafText=inAsset&&pathname.startsWith('/baru/return/')?'Catat retur':inAsset&&action&&pathname.startsWith('/uangsupplier')?action.replace('dokumen','pembayaran'):[context,action].filter(Boolean).join(' / ');
    if(crumbs){
      const items:HTMLLIElement[]=[];
      if(fromReport){const li=document.createElement('li'),text=document.createElement('span');text.textContent='Laporan';li.append(text);items.push(li);}
      else if(nested){
        const parent=document.createElement('li');
        // The immediate parent is already offered by Back. Keep its breadcrumb
        // label; link only a genuinely different higher ancestor.
        const label=document.createElement(target.split('?')[0]==='/pembelian'?'span':'a');
        if(label instanceof HTMLAnchorElement)label.href='/pembelian';
        label.textContent='Pembelian';parent.append(label);items.push(parent);
        if(inAsset){const category=document.createElement('li'),link=document.createElement('a');link.href='/pembelian-aset?tab='+asset;link.textContent='Aset Tetap';category.append(link);items.push(category);}
      }
      const leaf=document.createElement('li');const span=document.createElement('span');span.setAttribute('aria-current','page');span.textContent=leafText;leaf.append(span);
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
  },[family,pathname,identity.actor_id,identity.company_id,evidence?.actor_id,evidence?.company_id,evidence?.document_id,evidence?.kind,back,asset,blocked]);
}
