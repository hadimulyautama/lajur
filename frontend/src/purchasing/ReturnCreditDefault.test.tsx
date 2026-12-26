import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,render,screen} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {createMemoryRouter,RouterProvider} from 'react-router-dom';
import {PurchasingApplication} from './App';
import type {Schema,Session} from './api';
const id=(n:number)=>n.toString(16).padStart(8,'0')+'-1111-4111-8111-111111111111';
const session:Session={api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Perusahaan sintetis',csrf_token:'c'.repeat(43),today:'2026-12-20',capabilities:{read:true,write:true}};
const reply=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status,headers:{'Content-Type':'application/json'}});
const source:Schema['PurchaseSource']={kind:'direct_invoice',document_id:id(21),version_id:id(22),revision:1,number:'INV-SYN',supplier:{value:id(20),label:'Pemasok sintetis'},source_on:'2026-12-01',available_minor:'10000',warehouse:{value:id(26),label:'Gudang'},received_on:'2026-12-01',recognized_on:'2026-12-01',items:[{order_item_id:id(23),label:'Barang sumber',unit:'unit',base_unit:'unit',quantity:'1',remaining:'1',value_minor:'10000'}],can_create:true,hold_reason:null};
const account={value:'1190',label:'1190 · Piutang Retur Pemasok'};
let client:QueryClient;
afterEach(()=>{cleanup();client.clear();sessionStorage.clear();vi.unstubAllGlobals();});
function mount(credit:()=>Response){
 vi.stubGlobal('matchMedia',vi.fn(()=>({matches:false,addEventListener:vi.fn(),removeEventListener:vi.fn()})));
 vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL)=>{
  const u=new URL(String(input),'https://fixture.invalid');
  if(u.pathname.endsWith('/bootstrap'))return reply(session);
  if(u.pathname.endsWith('/supplier-credit-default'))return credit();
  if(u.pathname.endsWith('/sources/'+id(21)))return reply(source);
  if(u.pathname.endsWith('/choices'))return reply({items:[],page:1,more:false});
  throw Error('Permintaan tak terduga '+u.pathname);
 }));
 client=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0},mutations:{retry:false}}});
 render(<QueryClientProvider client={client}><RouterProvider router={createMemoryRouter([{path:'*',element:<PurchasingApplication/>}],{initialEntries:['/baru/return/'+id(21)]})}/></QueryClientProvider>);
 return screen.findByRole('combobox',{name:/Akun/});
}
it('a new return starts from the company credit account',async()=>{
 expect(await mount(()=>reply({company_id:session.company_id,revision:1,account,valid:true,issue:null}))).toHaveValue(account.label);
});
it.each([
 ['belum diatur',()=>reply({company_id:session.company_id,revision:0,account:null,valid:false,issue:'setup_required'})],
 ['sudah nonaktif',()=>reply({company_id:session.company_id,revision:1,account,valid:false,issue:'inactive'})],
 ['tidak memenuhi syarat',()=>reply({company_id:session.company_id,revision:1,account,valid:false,issue:'invalid'})],
 ['belum dapat dibaca',()=>reply({code:'unavailable',message:'Belum tersedia',fields:[],request_id:null},503)],
]as const)('the account stays empty and the form says why: %s',async(reason,credit)=>{
 expect(await mount(credit)).toHaveValue('');expect(screen.getByText(new RegExp(reason))).toBeVisible();
});
