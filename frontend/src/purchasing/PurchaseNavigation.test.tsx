import React from 'react';
import {afterEach,expect,test,vi} from 'vitest';
import {render,cleanup,act,waitFor} from '@testing-library/react';
import {QueryClient,QueryClientProvider,useQuery} from '@tanstack/react-query';
import {usePurchaseNavigation} from './usePurchaseNavigation';
import {usePurchaseDocumentEvidence} from './usePurchaseDocumentEvidence';
import {usePurchaseShellGuard} from './usePurchaseShellGuard';
const id='11111111-1111-4111-8111-111111111111',other='22222222-2222-4222-8222-222222222222';
const identity={actor_id:'actor-fixture',company_id:'company-fixture-A'};
const key=(company=identity.company_id,document=id)=>['purchasing',identity.actor_id,company,'document',document];
function frame(stages=['tagihan','retur','utang']){
 document.body.innerHTML='<main id="main-content"><section data-purchase-shell><div class="page-location"><nav><ol id="page-breadcrumb"><li>Pembelian</li></ol></nav><div class="page-heading-row"><h1>Pembelian</h1><a id="page-back" href="/pembelian">Kembali</a></div></div><nav data-purchase-navigation>'+stages.map(s=>'<a data-purchase-stage="'+s+'" href="/pembelian/'+s+'">'+s+'<span aria-hidden="true">→</span></a>').join('')+'</nav><p data-purchase-context></p></section><div id="lajur-purchasing"><p role="alert">Periksa hasil</p></div></main>';
}
function Probe({path='/dokumen/'+id,company=identity.company_id,document=id,blocked=false,queryCompany=company}:{path?:string;company?:string;document?:string;blocked?:boolean;queryCompany?:string}){
 const scoped={...identity,company_id:company};
 const evidence=usePurchaseDocumentEvidence(scoped,document,key(queryCompany,document));
 usePurchaseNavigation({family:'purchasing',pathname:path,identity:scoped,evidence,back:'/pembelian/penyelesaian/retur?q=fixture&page=2',blocked});
 return <output>{evidence?.kind as string||'unknown'}</output>;
}
const snapshot=(document_id=id,kind='return')=>({summary:{document_id,kind},document:{document_id,kind}});
const active=()=>[...document.querySelectorAll('[data-purchase-stage][aria-current="page"]')].map(a=>a.getAttribute('data-purchase-stage'));
afterEach(()=>{cleanup();document.body.replaceChildren();vi.restoreAllMocks();});
test('one server shell and native keyboard anchors survive stage changes without React rebuilding them',()=>{
 frame();const shell=document.querySelector('[data-purchase-shell]');const anchor=document.querySelector<HTMLAnchorElement>('[data-purchase-stage="utang"]')!;
 function Local({path}:{path:string}){usePurchaseNavigation({family:'purchasing',pathname:path,identity,back:'/pembelian'});return <p>Panel</p>;}
 const view=render(<Local path="/tagihan"/>);expect(active()).toEqual(['tagihan']);anchor.focus();expect(document.activeElement).toBe(anchor);
 view.rerender(<Local path="/retur"/>);expect(active()).toEqual(['retur']);expect(document.querySelector('[data-purchase-shell]')).toBe(shell);expect(document.activeElement).toBe(anchor);expect(document.querySelectorAll('h1')).toHaveLength(1);expect(document.querySelectorAll('[data-purchase-stage]')).toHaveLength(3);
 view.rerender(<Local path="/dokumen/invalid"/>);expect(active()).toEqual([]);
});
test('observer never fetches; current scoped successful detail supplies the returned kind and ID',async()=>{
 frame();const fetch=vi.spyOn(globalThis,'fetch');const client=new QueryClient({defaultOptions:{queries:{retry:false}}});
 const view=render(<QueryClientProvider client={client}><Probe/></QueryClientProvider>);
 expect(active()).toEqual([]);expect(fetch).not.toHaveBeenCalled();
 act(()=>{client.setQueryData(key(),snapshot());});
 await waitFor(()=>expect(active()).toEqual(['retur']));expect(view.getByText('return')).toBeTruthy();expect(fetch).not.toHaveBeenCalled();
 expect(document.querySelector('#page-back')?.getAttribute('href')).toBe('/pembelian/penyelesaian/retur?q=fixture&page=2');
});
test('old cache, changed ID, wrong returned document and mismatched summary are never classified',async()=>{
 frame();const client=new QueryClient();client.setQueryData(key(),snapshot());
 const view=render(<QueryClientProvider client={client}><Probe/></QueryClientProvider>);expect(active()).toEqual([]);
 act(()=>{client.setQueryData(key(),snapshot(other));});await waitFor(()=>expect(view.getByText('unknown')).toBeTruthy());expect(active()).toEqual([]);
 act(()=>{client.setQueryData(key(),{summary:{document_id:id,kind:'invoice'},document:{document_id:id,kind:'return'}});});await waitFor(()=>expect(active()).toEqual([]));
 act(()=>{client.setQueryData(key(),snapshot());});await waitFor(()=>expect(active()).toEqual(['retur']));
 view.rerender(<QueryClientProvider client={client}><Probe document={other} path={'/dokumen/'+other}/></QueryClientProvider>);expect(active()).toEqual([]);
});
test('tenant change and incorrectly bound query cannot reuse another company metadata',async()=>{
 frame();const client=new QueryClient();const view=render(<QueryClientProvider client={client}><Probe/></QueryClientProvider>);
 act(()=>{client.setQueryData(key(),snapshot());});await waitFor(()=>expect(active()).toEqual(['retur']));
 view.rerender(<QueryClientProvider client={client}><Probe company="company-fixture-B"/></QueryClientProvider>);expect(active()).toEqual([]);
 view.rerender(<QueryClientProvider client={client}><Probe company="company-fixture-B" queryCompany={identity.company_id}/></QueryClientProvider>);expect(active()).toEqual([]);
});
test('failed or in-flight refresh removes evidence and retry only restores after successful current read',async()=>{
 frame();const client=new QueryClient({defaultOptions:{queries:{retry:false}}});render(<QueryClientProvider client={client}><Probe/></QueryClientProvider>);
 act(()=>{client.setQueryData(key(),snapshot());});await waitFor(()=>expect(active()).toEqual(['retur']));
 await act(async()=>{await client.fetchQuery({queryKey:key(),queryFn:async()=>{throw Error('fixture unavailable');},retry:false}).catch(()=>{});});
 await waitFor(()=>expect(active()).toEqual([]));
 await act(async()=>{await client.fetchQuery({queryKey:key(),queryFn:async()=>snapshot(id,'invoice'),staleTime:0});});await waitFor(()=>expect(active()).toEqual(['tagihan']));
});
test('DP-only retains an available order parent without adding money destination',()=>{
 frame(['pemesanan','tagihan','retur']);function DP(){usePurchaseNavigation({family:'purchasing',pathname:'/dp/pesanan/'+id,identity,back:'/pembelian?tab=pemesanan'});return null;}
 render(<DP/>);expect(active()).toEqual(['pemesanan']);expect(document.querySelector('[data-purchase-stage="pembayaran"]')).toBeNull();expect(document.querySelector('[data-purchase-context]')?.textContent).toBe('Uang muka pemasok');
});
test('passive navigation subscription preserves the existing detail fetch on invalidation and refetch',async()=>{
 frame();const client=new QueryClient({defaultOptions:{queries:{retry:false}}});const request=vi.fn(async()=>snapshot());
 function Detail(){useQuery({queryKey:key(),queryFn:request});return <p>Detail fixture</p>;}
 const view=render(<QueryClientProvider client={client}><Probe/><Detail/></QueryClientProvider>);
 await waitFor(()=>expect(active()).toEqual(['retur']));expect(request).toHaveBeenCalledTimes(1);
 view.rerender(<QueryClientProvider client={client}><Probe path={'/dokumen/'+id+'/ubah'}/><Detail/></QueryClientProvider>);
 await act(async()=>{await client.invalidateQueries({queryKey:key(),exact:true});});
 await waitFor(()=>expect(request).toHaveBeenCalledTimes(2));expect(active()).toEqual(['retur']);
 await act(async()=>{await client.refetchQueries({queryKey:key(),exact:true});});expect(request).toHaveBeenCalledTimes(3);expect(client.getQueryState(key())?.error).toBeNull();expect(active()).toEqual(['retur']);
});
test('unknown result guards shell links and moves focus to recovery without changing their targets',()=>{
 frame();const client=new QueryClient();const view=render(<QueryClientProvider client={client}><Probe path="/retur" blocked/></QueryClientProvider>);
 const anchor=document.querySelector<HTMLAnchorElement>('[data-purchase-stage="tagihan"]')!;const event=new MouseEvent('click',{bubbles:true,cancelable:true});anchor.dispatchEvent(event);expect(event.defaultPrevented).toBe(true);expect(document.activeElement?.getAttribute('role')).toBe('alert');
 view.unmount();const next=new MouseEvent('click',{bubbles:true,cancelable:true});anchor.addEventListener('click',e=>e.preventDefault(),{once:true});expect(anchor.getAttribute('href')).toBe('/pembelian/tagihan');
});
test('nested DP/payment pending or denied state guards shell independently and cleans up on recovery or unmount',()=>{
 frame();function Nested({blocked}:{blocked:boolean}){usePurchaseShellGuard(blocked);return <p>Nested fixture</p>;}
 function Parent({blocked,show=true}:{blocked:boolean;show?:boolean}){usePurchaseNavigation({family:'purchasing',pathname:'/retur',identity,back:'/pembelian'});return show?<Nested blocked={blocked}/>:null;}
 const view=render(<Parent blocked/>);const anchor=document.querySelector<HTMLAnchorElement>('[data-purchase-stage="tagihan"]')!;anchor.href='#fixture';
 const click=()=>{const event=new MouseEvent('click',{bubbles:true,cancelable:true});anchor.dispatchEvent(event);return event.defaultPrevented;};
 expect(click()).toBe(true);view.rerender(<Parent blocked={false}/>);expect(click()).toBe(false);
 view.rerender(<Parent blocked/>);expect(click()).toBe(true);view.rerender(<Parent blocked show={false}/>);expect(click()).toBe(false);
});
test('DP back does not invent an unavailable procurement destination',()=>{
 frame(['tagihan','retur']);function DP(){usePurchaseNavigation({family:'purchasing',pathname:'/dp/dokumen/'+id,identity,back:'/pembelian?tab=pemesanan'});return null;}
 render(<DP/>);expect(active()).toEqual([]);expect(document.querySelector('#page-back')?.getAttribute('href')).toBe('/pembelian');
});
test('normal nested recovery without an error alert explains blocked navigation and receives focus',()=>{
 frame();document.querySelector('#lajur-purchasing')!.innerHTML='<section><h2>Hasil belum diketahui</h2><p role="status">Periksa permintaan yang sama</p></section>';
 const message=document.createElement('p');message.id='navigation-pending';message.setAttribute('role','alert');message.hidden=true;document.querySelector('[data-purchase-shell]')!.append(message);
 function Nested({blocked}:{blocked:boolean}){usePurchaseShellGuard(blocked);return null;}
 const view=render(<Nested blocked/>);const anchor=document.querySelector<HTMLAnchorElement>('#page-back')!;const event=new MouseEvent('click',{bubbles:true,cancelable:true});anchor.dispatchEvent(event);
 expect(event.defaultPrevented).toBe(true);expect(message.hidden).toBe(false);expect(message.textContent).toContain('Kembali tidak membatalkan transaksi');expect(document.activeElement).toBe(message);
 view.rerender(<Nested blocked={false}/>);expect(message.hidden).toBe(true);expect(message.textContent).toBe('');
});
