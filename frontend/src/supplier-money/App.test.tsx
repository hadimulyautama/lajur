import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest';
import {render,screen,waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {createMemoryRouter,RouterProvider} from 'react-router-dom';
import {SupplierMoneyApplication,SupplierMoneyRecovery} from './App';
import {remember,pending,type Schema,type Session,type WriteCommand,type Pending} from './api';
const id=(n:number)=>n.toString(16).padStart(8,'0')+'-1111-4111-8111-111111111111';
const s:Session={api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Perusahaan Uji',csrf_token:'c'.repeat(43),today:'2026-12-09',capabilities:{read:true,write:true}};
const command:WriteCommand={company_id:s.company_id,request_id:id(3),event_id:id(4),document_id:id(5),revision:0,kind:'advance_refund',action:'create',reason:'',fingerprint:'a'.repeat(64),input:{source:{scope:'goods_order',owner_document_id:id(6),advance_event_id:id(7)},date:s.today,amount_minor:'10000',cash_account:'1110',reference:'Refund pemasok'}};
const receipt={document_id:command.document_id,event_id:command.event_id,revision:1,number:'RDP-2026-000001',replayed:false};
const detail:Schema['SupplierMoneyDetail']={summary:{document_id:id(5),event_id:id(4),revision:1,number:receipt.number,kind:'advance_refund',status:'active',date:s.today,supplier:{value:id(8),label:'Pemasok Contoh'},amount_minor:'10000',reference:'Refund pemasok',detail_path:'/pembelian/penyelesaian/uangsupplier/dokumen/'+id(5)},input:command.input!,actions:{update:{allowed:true,reason:null},delete:{allowed:false,reason:'Periode terkunci.'}},cash_account:{value:'1110',label:'Kas Operasional'},sources:[{number:'DP-2026-000005',source_path:'/pembelian/dokumen/'+id(6),amount_minor:'10000'}]};
const response=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status,headers:{'Content-Type':'application/json'}});
const page=(items:unknown[])=>({items,pagination:{page:1,per_page:20,more:false,total:items.length}});
const err=(code='not_found',status=404)=>response({code,message:'Hasil belum diketahui.',fields:[],request_id:command.request_id},status);
let calls:{path:string;method:string;body?:unknown}[],handler:(path:string,init?:RequestInit)=>Promise<Response>;
function saved(){return remember(s,command,{label:'Refund pemasok',date:s.today,amount_minor:'10000',reference:'Refund pemasok'});}
function mount(path='/uangsupplier',value?:Pending){const cache=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0},mutations:{retry:false}}});const resolved=vi.fn(),cancelled=vi.fn(),access=vi.fn();const router=createMemoryRouter([{path:'/uangsupplier/*',element:value?<SupplierMoneyRecovery session={s} value={value} resolved={resolved} cancelled={cancelled} access={access}/>:<SupplierMoneyApplication parent={s}/>}],{initialEntries:[path]});render(<QueryClientProvider client={cache}><RouterProvider router={router}/></QueryClientProvider>);return{resolved,cancelled,access,router};}
beforeEach(()=>{sessionStorage.clear();calls=[];vi.stubGlobal('matchMedia',vi.fn(()=>({matches:false,addEventListener:vi.fn(),removeEventListener:vi.fn()})));handler=async path=>path.endsWith('/bootstrap')?response(s):path.includes('/history')?response(page([])):path.endsWith('/documents/'+id(5))?response(detail):path.includes('/documents?')?response(page([detail.summary])):err();vi.stubGlobal('fetch',vi.fn(async(path:RequestInfo|URL,init?:RequestInit)=>{calls.push({path:String(path),method:init?.method??'GET',body:init?.body?JSON.parse(String(init.body)):undefined});return handler(String(path),init);}));});
afterEach(()=>vi.unstubAllGlobals());
describe('supplier money workspace and recovery',()=>{
 it('lists server-paged transactions and opens their detail without writes',async()=>{mount();const link=await screen.findByRole('link',{name:/Pemasok Contoh/});expect(calls.find(v=>v.path.includes('/documents?'))?.path).toContain('per_page=20');await userEvent.click(link);expect(await screen.findByRole('heading',{name:receipt.number})).toBeVisible();expect(screen.getByRole('link',{name:'DP-2026-000005'})).toHaveAttribute('href',detail.sources[0].source_path);expect(screen.getByText('Kas Operasional · 1110')).toBeVisible();expect(screen.getByText('Hapus: Periode terkunci.')).toBeVisible();expect(calls.every(v=>v.method==='GET')).toBe(true);});
 it('preserves filtered-list context through edit then cancel',async()=>{const ui=mount('/uangsupplier?q=Pemasok&page=2');await userEvent.click(await screen.findByRole('link',{name:/Pemasok Contoh/}));await userEvent.click(await screen.findByRole('link',{name:'Ubah'}));await userEvent.click(await screen.findByRole('button',{name:'Batal'}));await userEvent.click(await screen.findByRole('link',{name:'← Kembali'}));await waitFor(()=>expect(ui.router.state.location.pathname+ui.router.state.location.search).toBe('/uangsupplier?q=Pemasok&page=2'));expect(calls.every(v=>v.method==='GET')).toBe(true);});
 it('holds a foreign bootstrap and never loads documents',async()=>{handler=async()=>response({...s,company_id:id(99)});mount();expect(await screen.findByRole('alert')).toHaveTextContent('Perusahaan atau akses berubah');expect(calls).toHaveLength(1);});
 it('does not interpret missing request status as rollback or resend',async()=>{handler=async()=>err();const value=saved();mount('/uangsupplier',value);expect(await screen.findByRole('alert')).toHaveTextContent('Hasil belum diketahui');expect(calls).toHaveLength(1);expect(calls[0].method).toBe('GET');expect(pending(s)).toEqual(value);});
 it('explicit retry sends the identical full body once and validates receipt',async()=>{handler=async(path,init)=>init?.method==='POST'?response(receipt):err();const value=saved();const ui=mount('/uangsupplier',value);await screen.findByRole('alert');await userEvent.click(screen.getByRole('button',{name:'Kirim ulang yang sama'}));await waitFor(()=>expect(ui.resolved).toHaveBeenCalledWith(receipt));expect(calls.filter(v=>v.method==='POST')).toEqual([{path:'/api/v1/purchasing/supplier-money/commands',method:'POST',body:command}]);expect(ui.cancelled).not.toHaveBeenCalled();});
 it('only a matching cancellation tombstone releases correction',async()=>{handler=async(path,init)=>init?.method==='POST'?response({state:'cancelled',request_id:command.request_id}):err();const value=saved();const ui=mount('/uangsupplier',value);await screen.findByRole('alert');await userEvent.click(screen.getByRole('button',{name:'Perbaiki isian'}));await waitFor(()=>expect(ui.cancelled).toHaveBeenCalledWith(value));expect(calls.at(-1)?.path).toMatch(/cancel-request$/);expect(calls.at(-1)?.body).toEqual(command);expect(ui.resolved).not.toHaveBeenCalled();});
 it('mismatched ACK keeps the request held instead of resolving it',async()=>{handler=async()=>response({...receipt,event_id:id(99)});const value=saved();const ui=mount('/uangsupplier',value);expect(await screen.findByRole('alert')).toHaveTextContent('Bukti transaksi tidak sesuai');expect(ui.resolved).not.toHaveBeenCalled();expect(ui.cancelled).not.toHaveBeenCalled();expect(pending(s)).toEqual(value);});
});

it('keeps server filters and page size while changing transaction kind, then resets only page',async()=>{
 const ui=mount('/uangsupplier?q=Pemasok&page=2&per_page=10');await screen.findByRole('link',{name:/Pemasok Contoh/});
 await userEvent.selectOptions(screen.getByRole('combobox',{name:'Jenis transaksi'}),'advance_refund');
 await waitFor(()=>expect(new URLSearchParams(ui.router.state.location.search).get('kind')).toBe('advance_refund'));
 const params=new URLSearchParams(ui.router.state.location.search);expect(params.get('q')).toBe('Pemasok');expect(params.get('per_page')).toBe('10');expect(params.has('page')).toBe(false);
 await waitFor(()=>expect(calls.filter(v=>v.path.includes('/documents?')).at(-1)?.path).toContain('kind=advance_refund'));
 expect(calls.every(v=>v.method==='GET')).toBe(true);
});
it('does not expose create actions to a read-only bootstrap',async()=>{
 const original=handler;handler=async(path,init)=>path.endsWith('/bootstrap')?response({...s,capabilities:{read:true,write:false}}):original(path,init);
 mount();await screen.findByRole('link',{name:/Pemasok Contoh/});
 expect(screen.queryByRole('link',{name:/Bayar beberapa tagihan/})).not.toBeInTheDocument();expect(screen.queryByRole('link',{name:'Terima sisa DP'})).not.toBeInTheDocument();
 expect(document.querySelector('.transaction-heading-actions')).toBeNull();expect(screen.getByRole('combobox',{name:'Jenis transaksi'})).toBeEnabled();expect(calls.every(v=>v.method==='GET')).toBe(true);
});
