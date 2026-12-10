import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest';
import {render,screen,waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {createMemoryRouter,RouterProvider} from 'react-router-dom';
import {SupplierMoneyApplication} from './App';
import {pending,type Command,type Schema,type Session} from './api';

const id=(n:number)=>n.toString(16).padStart(8,'0')+'-1111-4111-8111-111111111111';
const session:Session={api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Perusahaan Uji',csrf_token:'c'.repeat(43),today:'2026-12-10',capabilities:{read:true,write:true}};
const invoice={scope:'direct_goods' as const,document_id:id(30),version_id:id(30),revision:1};
const detail:Schema['SupplierMoneyDetail']={summary:{document_id:id(50),event_id:id(50),revision:1,number:'BYP-2026-001',kind:'single_payment',status:'active',date:'2026-12-01',supplier:{value:id(20),label:'Pemasok Contoh'},amount_minor:'3000000000',reference:'Bayar pertama',detail_path:'/pembelian/penyelesaian/uangsupplier/dokumen/'+id(50)},input:{supplier_id:id(20),date:'2026-12-01',amount_minor:'3000000000',cash_account:'1110',reference:'Bayar pertama',allocations:[{source:invoice,amount_minor:'3000000000'}]},cash_account:{value:'1110',label:'Bank A'},sources:[{number:'PB-2026-030',source_path:'/pembelian/tagihan/'+id(30),amount_minor:'3000000000'}],actions:{update:{allowed:true,reason:null},delete:{allowed:true,reason:null}}};
const response=(value:unknown,status=200)=>new Response(JSON.stringify(value),{status,headers:{'Content-Type':'application/json'}});
const page=(items:unknown[])=>({items,pagination:{page:1,per_page:20,more:false,total:items.length}});
let calls:{path:string;method:string;body?:Command}[],unknownAck:boolean;
const assign=vi.fn();
function mount(path:string){
 const cache=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0},mutations:{retry:false}}});
 const router=createMemoryRouter([{path:'/uangsupplier/*',element:<SupplierMoneyApplication parent={session}/>}],{initialEntries:[path]});
 render(<QueryClientProvider client={cache}><RouterProvider router={router}/></QueryClientProvider>);
 return router;
}
beforeEach(()=>{
 sessionStorage.clear();calls=[];unknownAck=false;assign.mockReset();
 vi.stubGlobal('confirm',vi.fn(()=>true));
 const browserWindow=window;
 // Native-source return is an actual document navigation. Observe the requested
 // destination without asking jsdom to leave its synthetic document.
 vi.stubGlobal('window',new Proxy(browserWindow,{get(target,key){
  if(key==='location')return {assign};
  const value=Reflect.get(target,key,target);
  return (key==='addEventListener'||key==='removeEventListener')?value.bind(target):value;
 }}));
 vi.stubGlobal('matchMedia',vi.fn(()=>({matches:false,addEventListener:vi.fn(),removeEventListener:vi.fn()})));
 vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL,init?:RequestInit)=>{
  const path=String(input),method=init?.method??'GET',body=init?.body?JSON.parse(String(init.body))as Command:undefined;
  calls.push({path,method,body});
  if(path.endsWith('/bootstrap'))return response(session);
  if(path.endsWith('/documents/'+id(50)))return response(detail);
  if(path.includes('/history?'))return response(page([]));
  if(path.endsWith('/preview'))return response({fingerprint:'a'.repeat(64),kind:'single_payment',action:'update',date:'2026-12-01',supplier:detail.summary.supplier,amount_minor:body!.input!.amount_minor,cash_change_minor:'0',cash_effects:[],advance_effects:[],invoice_effects:[],journal:[],reversal_journal:[],message:'Dampak dari server.'});
  if(path.endsWith('/commands')){
   if(unknownAck)throw new TypeError('ACK terputus');
   return response({document_id:body!.document_id,event_id:body!.event_id,revision:2,number:'BYP-2026-001',replayed:false},201);
  }
  if(path.includes('/requests/'))return response({code:'not_found',message:'Hasil belum diketahui.',fields:[],request_id:null},404);
  if(path.endsWith('/cancel-request'))return response({state:'cancelled',request_id:body!.request_id});
  throw new Error('Unexpected '+method+' '+path);
 }));
});
afterEach(()=>{vi.unstubAllGlobals();vi.restoreAllMocks();});

describe('single payment source return — synthetic UI only',()=>{
 it.each([
  '/pembelian/tagihan/'+id(30)+'?bayar_page=2&per_page=50#riwayat-pembayaran',
  '/pembelian-aset/dokumen/'+id(30)+'?pay_page=2&per_page=50#riwayat-pembayaran',
 ])('retains native %s through detail, Ubah and Batal without any write',async(source)=>{
  const router=mount('/uangsupplier/dokumen/'+id(50)+'?'+new URLSearchParams({from:source}));
  expect(await screen.findByRole('link',{name:'← Kembali'})).toHaveAttribute('href',source);
  await userEvent.click(screen.getByRole('link',{name:'Ubah'}));
  expect(router.state.location.state).toMatchObject({returnTo:source});
  await userEvent.click(await screen.findByRole('button',{name:'Batal'}));
  expect(assign).toHaveBeenCalledExactlyOnceWith(source);
  expect(calls.every(v=>v.method==='GET')).toBe(true);
 });

 it('retains native query and anchor through uncertain ACK, Perbaiki isian, then Batal',async()=>{
  unknownAck=true;
  const source='/pembelian/tagihan/'+id(30)+'?bayar_page=2&per_page=50#riwayat-pembayaran';
  const router=mount('/uangsupplier/dokumen/'+id(50)+'/ubah?'+new URLSearchParams({from:source}));
  await userEvent.type(await screen.findByRole('textbox',{name:'Alasan koreksi'}),'Salah catat');
  const save=screen.getByRole('button',{name:'Simpan Perubahan'});await waitFor(()=>expect(save).toBeEnabled());
  await userEvent.click(save);
  expect(await screen.findByRole('heading',{name:'Periksa hasil penyimpanan'})).toBeVisible();
  await screen.findByText('Hasil belum diketahui.');
  const exact=pending(session);expect(exact).toMatchObject({command:{kind:'single_payment',action:'update',document_id:id(50)}});
  await userEvent.click(screen.getByRole('button',{name:'Perbaiki isian'}));
  expect(await screen.findByRole('button',{name:'Batal'})).toBeVisible();
  expect(router.state.location.state).toMatchObject({returnTo:source});
  await userEvent.click(screen.getByRole('button',{name:'Batal'}));
  expect(assign).toHaveBeenCalledExactlyOnceWith(source);
  expect(calls.filter(v=>v.path.endsWith('/commands'))).toHaveLength(1);
  expect(calls.find(v=>v.path.endsWith('/cancel-request'))?.body).toEqual(exact&&'command'in exact?exact.command:undefined);
 });

 it('ignores a foreign from on detail and editor, returning only to its verified invoice',async()=>{
  const router=mount('/uangsupplier/dokumen/'+id(50)+'?'+new URLSearchParams({from:'//outside.invalid/leak'}));
  expect(await screen.findByRole('link',{name:'← Kembali'})).toHaveAttribute('href',detail.sources[0].source_path);
  await userEvent.click(screen.getByRole('link',{name:'Ubah'}));
  expect(router.state.location.state).toMatchObject({returnTo:detail.sources[0].source_path});
  await userEvent.click(await screen.findByRole('button',{name:'Batal'}));
  expect(assign).toHaveBeenCalledExactlyOnceWith(detail.sources[0].source_path);
  expect(calls.every(v=>v.method==='GET')).toBe(true);
 });
});
