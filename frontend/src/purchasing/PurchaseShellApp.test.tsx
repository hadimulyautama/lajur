import {readFileSync} from 'node:fs';
import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {act,cleanup,render,screen,waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {createMemoryRouter,RouterProvider} from 'react-router-dom';
import {PurchasingApplication} from './App';
import {Application as ReceivingApplication} from '../receiving/App';
import {remember as rememberAdvance,type Schema as AdvanceSchema} from '../advances/api';
import {remember as rememberMoney,type WriteCommand} from '../supplier-money/api';
import type {Session,Schema} from './api';

const shells=JSON.parse(readFileSync('src/purchasing/fixtures/server-shell.json','utf8')) as Record<string,string>;
const id=(n:number)=>n.toString(16).padStart(8,'0')+'-1111-4111-8111-111111111111';
const session:Session={api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Perusahaan fixture privat',csrf_token:'c'.repeat(43),today:'2026-12-11',capabilities:{read:true,write:true}};
let calls:{path:string;method:string}[],bootstrapReply:(value:Response)=>void,holdBootstrap:boolean,denied:boolean,readOnly:boolean;
const reply=(value:unknown,status=200)=>new Response(JSON.stringify(value),{status,headers:{'Content-Type':'application/json'}});
beforeEach(()=>{
 sessionStorage.clear();calls=[];holdBootstrap=false;denied=false;readOnly=false;
 vi.stubGlobal('matchMedia',vi.fn(()=>({matches:false,addEventListener:vi.fn(),removeEventListener:vi.fn()})));
 vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL,init?:RequestInit)=>{
  const path=String(input),url=new URL(path,'https://fixture.invalid');calls.push({path,method:init?.method??'GET'});
  if(url.pathname.endsWith('/bootstrap')){
   if(holdBootstrap)return new Promise<Response>(resolve=>{bootstrapReply=resolve;});
   if(denied)return reply({code:'forbidden',message:'Akses fixture ditolak.',fields:[],request_id:null},403);
   return reply({...session,capabilities:{read:true,write:!readOnly}});
  }
  if(/\/requests\//.test(url.pathname))return new Promise<Response>(()=>{});
  if(/\/(documents|sources|receipts|orders)$/.test(url.pathname))return reply({items:[],pagination:{page:Number(url.searchParams.get('page'))||1,per_page:Number(url.searchParams.get('per_page'))||20,more:false,total:0}});
  throw Error('Unexpected synthetic request '+path);
 }));
});
afterEach(()=>{cleanup();document.body.replaceChildren();sessionStorage.clear();vi.unstubAllGlobals();vi.restoreAllMocks();});
function mount(family:'receiving'|'purchasing',path:string){
 const rootId=family==='receiving'?'lajur-receiving':'lajur-purchasing';
 document.body.innerHTML='<main id="main-content" tabindex="-1">'+shells[family]+'<div id="'+rootId+'"></div></main>';
 const shell=document.querySelector('[data-purchase-shell]'),heading=document.querySelector('h1');
 const client=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0},mutations:{retry:false}}});
 const router=createMemoryRouter([{path:'*',element:family==='receiving'?<ReceivingApplication/>:<PurchasingApplication/>}],{initialEntries:[path]});
 const view=render(<QueryClientProvider client={client}><RouterProvider router={router}/></QueryClientProvider>,{container:document.getElementById(rootId)!});
 return {shell,heading,router,client,view};
}
function stable(shell:Element|null,heading:Element|null){
 expect(document.querySelector('[data-purchase-shell]')).toBe(shell);expect(document.querySelector('h1')).toBe(heading);expect(document.querySelectorAll('h1')).toHaveLength(1);
 expect(document.querySelectorAll('[data-purchase-navigation]')).toHaveLength(1);expect(document.querySelectorAll('[data-purchase-stage]')).toHaveLength(6);
 expect(document.querySelector('[data-purchase-stage="retur"]')).not.toBeNull();expect(document.querySelector('[data-purchase-stage="utang"]')).not.toBeNull();
}
it('Receiving retains the actual SSR shell during delayed bootstrap, empty list and source navigation',async()=>{
 holdBootstrap=true;const {shell,heading,router}=mount('receiving','/?q=fixture&page=2&per_page=50');stable(shell,heading);
 await act(async()=>{bootstrapReply(reply(session));});await screen.findByText('Belum ada penerimaan yang cocok.');stable(shell,heading);
 await userEvent.click(screen.getByRole('link',{name:'Terima barang'}));await screen.findByText('Tidak ada Pemesanan yang menunggu barang.');stable(shell,heading);
 expect(router.state.location.pathname).toBe('/orders');expect(document.querySelector('[data-purchase-stage="penerimaan"]')).toHaveAttribute('aria-current','page');expect(calls.every(c=>c.method==='GET')).toBe(true);
});
it.each([false,true])('Purchasing Retur keeps shell, active stage and list context through source/Back/Forward (mobile model=%s)',async mobile=>{
 vi.stubGlobal('matchMedia',vi.fn(()=>({matches:mobile,addEventListener:vi.fn(),removeEventListener:vi.fn()})));
 const {shell,heading,router}=mount('purchasing','/retur?q=fixture&page=2&per_page=50');await screen.findByText('Belum ada transaksi yang cocok.');stable(shell,heading);
 await userEvent.click(screen.getByRole('link',{name:/Catat retur/}));await screen.findByText('Tidak ada tagihan yang barangnya masih bisa diretur.');stable(shell,heading);
 expect(document.querySelector('#page-back')).toHaveAttribute('href','/pembelian/penyelesaian/retur?q=fixture&page=2&per_page=50');expect(document.querySelector('[data-purchase-stage="retur"]')).toHaveAttribute('aria-current','page');
 await act(async()=>{await router.navigate(-1);});await screen.findByText('Belum ada transaksi yang cocok.');expect(router.state.location.search).toBe('?q=fixture&page=2&per_page=50');stable(shell,heading);
 await act(async()=>{await router.navigate(1);});await screen.findByText('Tidak ada tagihan yang barangnya masih bisa diretur.');stable(shell,heading);expect(calls.every(c=>c.method==='GET')).toBe(true);
});
it('bootstrap denial keeps the shell and announces blocked navigation without dispatching a write',async()=>{
 denied=true;const {shell,heading}=mount('purchasing','/retur');await screen.findByText('Akses fixture ditolak.');stable(shell,heading);
 const event=new MouseEvent('click',{bubbles:true,cancelable:true});document.querySelector('#page-back')!.dispatchEvent(event);
 expect(event.defaultPrevented).toBe(true);expect(document.getElementById('navigation-pending')).not.toHaveAttribute('hidden');expect(document.activeElement).toBe(document.getElementById('navigation-pending'));expect(calls.every(c=>c.method==='GET')).toBe(true);
});
it('existing read-only capability hides creation actions while keeping navigation',async()=>{
 readOnly=true;const {shell,heading}=mount('purchasing','/retur');await screen.findByText('Belum ada transaksi yang cocok.');stable(shell,heading);
 expect(screen.queryByRole('link',{name:/Catat retur/})).toBeNull();expect(calls.every(c=>c.method==='GET')).toBe(true);
});
it.each(['advance','money']as const)('real nested %s recovery blocks shell before any error response and preserves the exact pending record',async kind=>{
 if(kind==='advance'){
  const command:AdvanceSchema['MoneyCommand']={company_id:session.company_id,request_id:id(3),document_id:id(4),event_id:id(5),revision:0,kind:'advance',action:'create',reason:'',fingerprint:'a'.repeat(64),source:{order:{document_id:id(10),version_id:id(11),revision:1},advance:null,invoice:null},input:{date:'2026-12-11',amount_minor:'1000',reference:'Fixture',cash_account:'1110',advance_account:'FixtureDP'}};
  rememberAdvance(session,command,{order_number:'FIX-01',date:'2026-12-11',amount_minor:'1000',reference:'Fixture'});
 }else{
  const command:WriteCommand={company_id:session.company_id,request_id:id(3),document_id:id(4),event_id:id(5),revision:0,kind:'batch_payment',action:'create',reason:'',fingerprint:'a'.repeat(64),input:{supplier_id:id(20),date:'2026-12-11',amount_minor:'1000',cash_account:'1110',reference:'Fixture',allocations:[{source:{scope:'receipt_invoice',document_id:id(30),version_id:id(31),revision:1},amount_minor:'1000'}]}};
  rememberMoney(session,command,{label:'Fixture',date:'2026-12-11',amount_minor:'1000',reference:'Fixture'});
 }
 const before=Object.fromEntries(Object.keys(sessionStorage).map(k=>[k,sessionStorage.getItem(k)]));
 const {shell,heading}=mount('purchasing',kind==='advance'?'/dp/pesanan/'+id(10):'/uangsupplier');
 await screen.findByRole('heading',{name:'Periksa hasil penyimpanan'});stable(shell,heading);
 const event=new MouseEvent('click',{bubbles:true,cancelable:true});document.querySelector('[data-purchase-stage="utang"]')!.dispatchEvent(event);
 expect(event.defaultPrevented).toBe(true);expect(document.activeElement).toBe(document.getElementById('navigation-pending'));expect(document.getElementById('navigation-pending')).toHaveTextContent('Kembali tidak membatalkan transaksi');
 expect(Object.fromEntries(Object.keys(sessionStorage).map(k=>[k,sessionStorage.getItem(k)]))).toEqual(before);expect(calls.every(c=>c.method==='GET')).toBe(true);
});

// A real editor round trip must preserve the caller's list, search and paging.
it.each([['ubah','Ubah',false],['hapus','Hapus',false],['duplikat','Duplikat',false],['ubah','Ubah',true],['hapus','Hapus',true],['duplikat','Duplikat',true]]as const)('Retur %s (%s) cancel retains list context (mobile=%s)',async(mode,label,mobile)=>{
 vi.stubGlobal('matchMedia',vi.fn(()=>({matches:mobile,addEventListener:vi.fn(),removeEventListener:vi.fn()})));
 vi.stubGlobal('confirm',vi.fn(()=>true));
 const supplier={value:id(20),label:'Pemasok sintetis'};
 const source:Schema['PurchaseSource']={kind:'invoice',document_id:id(21),version_id:id(22),revision:1,number:'SRC-SYN',supplier,source_on:'2026-12-01',available_minor:'10000',warehouse:null,received_on:'2026-12-01',recognized_on:'2026-12-01',items:[{order_item_id:id(23),label:'Barang sintetis',unit:'kg',base_unit:'kg',quantity:'10',remaining:'10',value_minor:'10000'}],can_create:true,hold_reason:null};
 const allowed={allowed:true,reason:null};
 const detail:Schema['PurchaseDetail']={summary:{document_id:id(24),event_id:id(25),revision:1,number:'RET-SYN',kind:'return',status:'active',date:'2026-12-01',supplier,source_number:'SRC-SYN',total_minor:'10000',remaining_minor:'10000',origin:'receipt',detail_path:'/pembelian/penyelesaian/dokumen/'+id(24)},document:{document_id:id(24),event_id:id(25),revision:1,number:'RET-SYN',kind:'return',source,input:{kind:'return',returned_on:'2026-12-01',vendor_credit_account:'1200',reference:'Retur sintetis',items:[{order_item_id:id(23),quantity:'10'}]}},actions:{update:allowed,delete:allowed,duplicate:allowed,create_return:allowed,refund:allowed,pay:allowed},history:[],history_page:{page:1,per_page:20,more:false,total:0}};
 const originalFetch=globalThis.fetch;
 vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL,init?:RequestInit)=>{
  const path=String(input),u=new URL(path,'http://fixture');
  if(u.pathname.endsWith('/documents/'+id(24))){calls.push({path,method:init?.method??'GET'});return reply(detail);}
  if(u.pathname.endsWith('/sources/'+id(21))){calls.push({path,method:init?.method??'GET'});return reply(source);}
  if(u.pathname.endsWith('/choices')){calls.push({path,method:init?.method??'GET'});return reply({items:[],pagination:{page:1,per_page:20,more:false,total:0}});}
  return originalFetch(input,init);
 }));
 const origin='/retur?q=fixture&page=2&per_page=50';
 const {shell,heading,router}=mount('purchasing','/retur');
 await screen.findByText('Belum ada transaksi yang cocok.');
 await act(async()=>{await router.navigate('/dokumen/'+id(24),{state:{returnTo:origin}});});
 await userEvent.click(await screen.findByRole('link',{name:label}));
 await screen.findByRole('button',{name:'Batal'});
 expect(router.state.location.pathname).toBe('/dokumen/'+id(24)+'/'+mode);
 await userEvent.click(screen.getByRole('button',{name:'Batal'}));
 await screen.findByRole('link',{name:'Ubah'});
 await waitFor(()=>expect(document.querySelector('#page-back')).toHaveAttribute('href','/pembelian/penyelesaian'+origin));
 expect(router.state.location.state).toMatchObject({returnTo:origin});
 await act(async()=>{await router.navigate(router.state.location.state!.returnTo);});
 await screen.findByText('Belum ada transaksi yang cocok.');expect(router.state.location.pathname+router.state.location.search).toBe(origin);stable(shell,heading);expect(calls.every(c=>c.method==='GET')).toBe(true);
});
