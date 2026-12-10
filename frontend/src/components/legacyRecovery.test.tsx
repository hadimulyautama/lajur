import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest';
import {render,screen,waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import * as receiving from '../receiving/api';
import * as purchasing from '../purchasing/api';
import {Application as ReceivingApplication,Recovery as ReceivingRecovery} from '../receiving/App';
import {PurchasingApplication,Recovery as PurchasingRecovery} from '../purchasing/App';
import {missingRecovery} from './RecoveryHold';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {createMemoryRouter,RouterProvider} from 'react-router-dom';
const id=(n:number)=>'30000000-0000-4000-8000-'+String(n).padStart(12,'0');
const session:receiving.Session={api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Perusahaan Contoh',csrf_token:'c'.repeat(48),today:'2026-12-10',capabilities:{read:true,write:true}};
const receive={request_id:id(3),receipt_id:id(4),event_id:id(5)};
const purchase={request_id:id(6),document_id:id(7),event_id:id(8),kind:'invoice' as const};
const cases=[{name:'Receiving',api:receiving,value:receive,prefix:'lajur-receiving-pending'}, {name:'Purchasing',api:purchasing,value:purchase,prefix:'lajur-purchasing-pending'}];
const key=(prefix:string,s=session)=>prefix+':'+s.actor_id+':'+s.company_id;
beforeEach(()=>sessionStorage.clear());
afterEach(()=>{vi.restoreAllMocks();vi.unstubAllGlobals();});
describe('legacy adapters use the shared financial recovery store',()=>{
 for(const c of cases){
  it(c.name+': preserves valid legacy bookkeeping and isolates actor/company',()=>{
   sessionStorage.setItem(key(c.prefix),JSON.stringify(c.value));expect(c.api.pending(session)).toEqual(c.value);
   for(const other of [{...session,actor_id:id(20)},{...session,company_id:id(21)}]){expect(c.api.pending(other)).toBeNull();c.api.forget(other);expect(c.api.pending(session)).toEqual(c.value);}
  });
  it(c.name+': corrupt records hold new writes without deleting evidence',()=>{
   for(const raw of ['{','null','{}',JSON.stringify({request_id:c.value.request_id}),JSON.stringify({...c.value,event_id:c.value.request_id}),JSON.stringify({...c.value,event_id:'not-an-id'})]){
    sessionStorage.setItem(key(c.prefix),raw);expect(c.api.pending(session)).toMatchObject({invalid:true});expect(sessionStorage.getItem(key(c.prefix))).toBe(raw);
   }
  });
  it(c.name+': storage read failure holds; failed cleanup does not throw',()=>{
   vi.spyOn(Storage.prototype,'getItem').mockImplementation(()=>{throw new Error('unavailable');});expect(c.api.pending(session)).toMatchObject({invalid:true});
   vi.spyOn(Storage.prototype,'removeItem').mockImplementation(()=>{throw new Error('unavailable');});expect(c.api.forget(session)).toBe(false);
  });
 }
 it('invalid and vanished records have no status dispatch or write action',()=>{
  const fetch=vi.fn();vi.stubGlobal('fetch',fetch);
  const view=render(<ReceivingRecovery session={session} value={missingRecovery()} onResolved={vi.fn()}/>);
  expect(screen.getByRole('heading',{name:'Hasil Simpan belum dapat dipastikan'})).toBeVisible();expect(screen.queryByRole('button')).not.toBeInTheDocument();
  view.rerender(<PurchasingRecovery session={session} value={{invalid:true,message:'Tidak dapat diverifikasi',request_id:id(9)}} resolved={vi.fn()} onAccessLost={vi.fn()}/>);
  expect(screen.getByText(/Nomor permintaan:/)).toBeVisible();expect(screen.queryByRole('button')).not.toBeInTheDocument();expect(fetch).not.toHaveBeenCalled();
 });
 for(const area of ['receiving','purchasing'] as const){
  it(area+': corrupt bookkeeping at app entry cannot render a new transaction form',async()=>{
   const prefix=area==='receiving'?'lajur-receiving-pending':'lajur-purchasing-pending';sessionStorage.setItem(key(prefix),'{');
   const fetch=vi.fn(async(url:RequestInfo|URL,init?:RequestInit)=>{expect(String(url)).toMatch(/\/bootstrap$/);expect(init?.body).toBeUndefined();return Response.json(session);});vi.stubGlobal('fetch',fetch);
   const cache=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0}}});
   const router=createMemoryRouter([{path:'*',element:area==='receiving'?<ReceivingApplication/>:<PurchasingApplication/>}],{initialEntries:[area==='receiving'?'/new/'+id(15):'/baru/invoice/'+id(16)]});
   render(<QueryClientProvider client={cache}><RouterProvider router={router}/></QueryClientProvider>);
   await screen.findByRole('heading',{name:'Hasil Simpan belum dapat dipastikan'});expect(screen.queryByRole('button',{name:/Simpan/})).not.toBeInTheDocument();expect(sessionStorage.getItem(key(prefix))).toBe('{');expect(fetch).toHaveBeenCalledTimes(1);
  });
 }
 for(const area of ['receiving','purchasing'] as const){
  it(area+': mismatched ACK and 404 keep the intent, only explicit GETs occur',async()=>{
   const resolved=vi.fn();let missing=false;const fetch=vi.fn(async(_url:RequestInfo|URL,init?:RequestInit)=>{expect(init?.body).toBeUndefined();return missing?Response.json({code:'not_found',message:'Tidak ditemukan',fields:[],request_id:null},{status:404}):Response.json({receipt_id:id(99),document_id:id(99),event_id:id(99),revision:1,number:'QA',replayed:true});});vi.stubGlobal('fetch',fetch);
   if(area==='receiving'){receiving.remember(session,receive);render(<ReceivingRecovery session={session} value={receive} onResolved={resolved}/>);}else{purchasing.remember(session,purchase);render(<PurchasingRecovery session={session} value={purchase} resolved={resolved} onAccessLost={vi.fn()}/>);}
   expect(fetch).not.toHaveBeenCalled();await userEvent.setup().click(screen.getByRole('button',{name:'Periksa status'}));await screen.findByText(/Status tidak cocok/);expect(resolved).not.toHaveBeenCalled();
   missing=true;await userEvent.setup().click(screen.getByRole('button',{name:'Periksa status'}));await screen.findByText(/Belum ditemukan/);expect(resolved).not.toHaveBeenCalled();expect((area==='receiving'?receiving:purchasing).pending(session)).toBeTruthy();expect(fetch).toHaveBeenCalledTimes(2);
  });
  it(area+': matching server ACK stays successful if local cleanup fails',async()=>{
   const resolved=vi.fn();const ack=area==='receiving'?{receipt_id:receive.receipt_id,event_id:receive.event_id,revision:1,number:'QA',replayed:true}:{document_id:purchase.document_id,event_id:purchase.event_id,revision:1,number:'QA',replayed:true};
   const fetch=vi.fn(async()=>Response.json(ack));vi.stubGlobal('fetch',fetch);vi.spyOn(Storage.prototype,'removeItem').mockImplementation(()=>{throw new Error('storage');});
   render(area==='receiving'?<ReceivingRecovery session={session} value={receive} onResolved={resolved}/>:<PurchasingRecovery session={session} value={purchase} resolved={resolved} onAccessLost={vi.fn()}/>);
   await userEvent.setup().click(screen.getByRole('button',{name:'Periksa status'}));await waitFor(()=>expect(resolved).toHaveBeenCalledExactlyOnceWith(ack));expect(fetch).toHaveBeenCalledTimes(1);
  });
 }
});
