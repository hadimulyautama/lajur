import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest';
import {readFileSync} from 'node:fs';
import {render,screen,waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {createMemoryRouter,RouterProvider} from 'react-router-dom';
import {PurchasingApplication} from './App';
import type {Schema as PurchaseSchema,Session} from './api';
import type {Schema as MoneySchema} from '../supplier-money/api';

// This regression is about receipt payment navigation, not the independent DP
// eligibility request or its writer. Both actual purchasing and money UIs run.
vi.mock('../advances/App',()=>({AdvancesApplication:()=>null,InvoiceAdvanceAction:()=>null}));

const id=(n:number)=>n.toString(16).padStart(8,'0')+'-1111-4111-8111-111111111111';
const session:Session={api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Perusahaan Uji',csrf_token:'c'.repeat(43),today:'2026-12-10',capabilities:{read:true,write:true}};
const supplier={value:id(20),label:'Pemasok Contoh'};
const source:PurchaseSchema['PurchaseSource']={kind:'receipt',document_id:id(3),version_id:id(4),revision:1,number:'TRM-2026-001',supplier,source_on:'2026-12-01',available_minor:'10000000000',warehouse:{value:id(6),label:'Gudang Contoh'},received_on:'2026-12-01',recognized_on:'2026-12-01',items:[{order_item_id:id(7),label:'Barang Contoh',unit:'kg',base_unit:'kg',quantity:'1000',remaining:'1000',value_minor:'10000000000'}],can_create:true,hold_reason:null};
const held={allowed:false,reason:'Tidak termasuk uji navigasi.'};
const document:PurchaseSchema['PurchaseDetail']={summary:{document_id:id(30),event_id:id(31),revision:1,number:'TP-2026-030',kind:'invoice',status:'active',date:'2026-12-01',supplier,source_number:source.number,total_minor:'10000000000',remaining_minor:'7000000000',origin:'receipt',detail_path:'/pembelian/penyelesaian/dokumen/'+id(30)},document:{document_id:id(30),event_id:id(31),revision:1,number:'TP-2026-030',kind:'invoice',source,input:{kind:'invoice',invoice_on:'2026-12-01',due_on:null,vendor_number:'INV-CONTOH',payable_account:'2110',reference:'Barang contoh',items:[{order_item_id:id(7),quantity:'1000'}]}},actions:{update:held,delete:held,duplicate:held,create_return:held,refund:held,pay:held},history:[],history_page:{page:1,per_page:20,more:false,total:0}};
const payment:PurchaseSchema['PurchasePaymentEntry']={id:id(50),source_id:null,kind:'payment',date:'2026-12-02',amount_minor:'3000000000',cash:{value:'1110',label:'Bank A'},journal_id:id(50),reference:'Bayar pertama',actor_label:'Operator Contoh',can_delete:false,hold_reason:null,parent:null,single:{document_id:id(50),revision:1,detail_path:'/pembelian/penyelesaian/uangsupplier/dokumen/'+id(50),status:'active',can_update:true,can_delete:true,hold_reason:null}};
const single:MoneySchema['SupplierMoneyDetail']={summary:{document_id:id(50),event_id:id(50),revision:1,number:'BYP-2026-001',kind:'single_payment',status:'active',date:'2026-12-02',supplier,amount_minor:'3000000000',reference:payment.reference,detail_path:payment.single!.detail_path},input:{supplier_id:supplier.value,date:'2026-12-02',amount_minor:'3000000000',cash_account:'1110',reference:payment.reference,allocations:[{source:{scope:'receipt_invoice',document_id:id(30),version_id:id(31),revision:1},amount_minor:'3000000000'}]},cash_account:payment.cash,sources:[{number:document.summary.number,source_path:document.summary.detail_path,amount_minor:'3000000000'}],actions:{update:{allowed:true,reason:null},delete:{allowed:true,reason:null}}};
const reply=(value:unknown,status=200)=>new Response(JSON.stringify(value),{status,headers:{'Content-Type':'application/json'}});
let calls:{path:string;method:string}[];
beforeEach(()=>{
 sessionStorage.clear();calls=[];
 const shells=JSON.parse(readFileSync('src/purchasing/fixtures/server-shell.json','utf8')) as {purchasing:string};
 globalThis.document.body.innerHTML='<main id="main-content" tabindex="-1">'+shells.purchasing+'<div id="lajur-purchasing"></div></main>';
 vi.stubGlobal('confirm',vi.fn(()=>true));
 vi.stubGlobal('matchMedia',vi.fn(()=>({matches:false,addEventListener:vi.fn(),removeEventListener:vi.fn()})));
 vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL,init?:RequestInit)=>{
  const path=String(input),u=new URL(path,'http://fixture');calls.push({path,method:init?.method??'GET'});
  if(u.pathname.endsWith('/bootstrap'))return reply(session);
  if(u.pathname==='/api/v1/purchasing/settlements/documents/'+id(30))return reply(document);
  if(u.pathname==='/api/v1/purchasing/supplier-money/documents/'+id(50))return reply(single);
  if(u.pathname.endsWith('/payments')){
   const page=Number(u.searchParams.get('page')),size=Number(u.searchParams.get('per_page'));
   return reply({items:[payment],pagination:{page,per_page:size,more:false,total:51}});
  }
  if(u.pathname.includes('/history'))return reply({items:[],pagination:{page:1,per_page:20,more:false,total:0}});
  throw new Error('Unexpected '+(init?.method??'GET')+' '+path);
 }));
});
afterEach(()=>{globalThis.document.body.replaceChildren();vi.unstubAllGlobals();vi.restoreAllMocks();});

describe('receipt invoice payment source return — synthetic UI only',()=>{
 it('returns from Ubah to receipt payment page2/50 and its history anchor without a write',async()=>{
  const path='/dokumen/'+id(30)+'?pay_page=2&pay_per_page=50';
  const cache=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0},mutations:{retry:false}}});
  const router=createMemoryRouter([{path:'*',element:<PurchasingApplication/>}],{initialEntries:[path]});
  render(<QueryClientProvider client={cache}><RouterProvider router={router}/></QueryClientProvider>,{container:globalThis.document.getElementById('lajur-purchasing')!});
  const action=await screen.findByRole('link',{name:'Ubah pembayaran'});
  expect(screen.getByRole('combobox',{name:'Jumlah riwayat pembayaran'})).toHaveValue('50');
  expect(calls.find(v=>v.path.includes('/payments?'))?.path).toContain('page=2&per_page=50');
  await userEvent.click(action);
  expect(router.state.location.pathname).toBe('/uangsupplier/dokumen/'+id(50)+'/ubah');
  expect(router.state.location.state).toMatchObject({returnTo:path+'#riwayat-pembayaran'});
  await waitFor(()=>expect(globalThis.document.getElementById('page-back')).toHaveAttribute('href','/pembelian/penyelesaian'+path+'#riwayat-pembayaran'));
  await userEvent.click(await screen.findByRole('button',{name:'Batal'}));
  await waitFor(()=>expect(router.state.location.pathname+router.state.location.search+router.state.location.hash).toBe(path+'#riwayat-pembayaran'));
  await screen.findByRole('link',{name:'Ubah pembayaran'});
  expect(screen.getByRole('combobox',{name:'Jumlah riwayat pembayaran'})).toHaveValue('50');
  expect(calls.filter(v=>v.path.includes('/payments?')).every(v=>new URL(v.path,'http://fixture').searchParams.get('page')==='2'&&new URL(v.path,'http://fixture').searchParams.get('per_page')==='50')).toBe(true);
  expect(calls.every(v=>v.method==='GET')).toBe(true);
 });
});
