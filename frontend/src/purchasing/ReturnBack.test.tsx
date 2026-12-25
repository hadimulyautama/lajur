import {readFileSync} from 'node:fs';
import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {cleanup,render,screen,waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {createMemoryRouter,RouterProvider} from 'react-router-dom';
import {PurchasingApplication} from './App';
import type {Schema,Session} from './api';
const shells=JSON.parse(readFileSync('src/purchasing/fixtures/server-shell.json','utf8')) as Record<string,string>;
const id=(n:number)=>n.toString(16).padStart(8,'0')+'-1111-4111-8111-111111111111';
const session:Session={api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Perusahaan sintetis',csrf_token:'c'.repeat(43),today:'2026-12-20',capabilities:{read:true,write:true}};
const reply=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status,headers:{'Content-Type':'application/json'}});
const supplier={value:id(20),label:'Pemasok sintetis'},bill=id(21),root='/pembelian/penyelesaian';
const receipt:Schema['PurchaseSource']={kind:'receipt',document_id:id(27),version_id:id(28),revision:1,number:'TB-SYN',supplier,source_on:'2026-12-01',available_minor:'10000',warehouse:null,received_on:'2026-12-01',recognized_on:'2026-12-01',items:[],can_create:true,hold_reason:null};
const source:Schema['PurchaseSource']={...receipt,kind:'invoice',document_id:bill,version_id:id(22),number:'TP-SYN',items:[{order_item_id:id(23),label:'Barang',unit:'unit',base_unit:'unit',quantity:'1',remaining:'1',value_minor:'10000'}]};
const yes={allowed:true,reason:null},no={allowed:false,reason:null};
const summary={document_id:bill,event_id:id(25),revision:1,number:'TP-SYN',kind:'invoice',status:'active',date:'2026-12-01',supplier,source_number:'TB-SYN',total_minor:'10000',remaining_minor:'0',origin:'receipt',detail_path:root+'/dokumen/'+bill};
const detail={summary,document:{document_id:bill,event_id:id(25),revision:1,number:'TP-SYN',kind:'invoice',source:receipt,input:{kind:'invoice',invoice_on:'2026-12-01',due_on:null,vendor_number:'F-1',payable_account:'2100',reference:'',items:[]}},actions:{update:no,delete:no,duplicate:no,create_return:yes,refund:no,pay:no},history:[],history_page:{page:1,per_page:20,more:false,total:0}};
let client:QueryClient,router:ReturnType<typeof createMemoryRouter>;
beforeEach(()=>{
 Object.defineProperty(HTMLElement.prototype,'scrollIntoView',{configurable:true,value:vi.fn()});
 vi.stubGlobal('matchMedia',vi.fn(()=>({matches:false,addEventListener:vi.fn(),removeEventListener:vi.fn()})));
 vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL)=>{
  const u=new URL(String(input),'https://fixture.invalid'),p=u.pathname,page=(items:unknown[])=>reply({items,pagination:{page:1,per_page:20,more:false,total:items.length}});
  if(p.endsWith('/bootstrap'))return reply(session);
  if(p.endsWith('/supplier-credit-default'))return reply({company_id:session.company_id,revision:0,account:null,valid:false,issue:'setup_required'});
  if(p.endsWith('/settlements/documents'))return page([summary]);if(p.endsWith('/sources'))return page([source]);
  if(p.endsWith('/sources/'+bill))return reply(source);if(p.endsWith('/settlements/documents/'+bill))return reply(detail);
  if(p.endsWith('/history')||p.endsWith('/payments'))return page([]);
  return reply({code:'not_found',message:'Tidak ada',fields:[],request_id:null},404);
 }));
});
afterEach(()=>{cleanup();client.clear();document.body.replaceChildren();sessionStorage.clear();vi.unstubAllGlobals();});
function mount(entry:string|{pathname:string;state:unknown}){
 document.body.innerHTML='<main id="main-content" tabindex="-1">'+shells.purchasing+'<div id="lajur-purchasing"></div></main>';
 client=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0}}});router=createMemoryRouter([{path:'*',element:<PurchasingApplication/>}],{basename:root,initialEntries:[typeof entry==='string'?root+entry:{...entry,pathname:root+entry.pathname}]});
 render(<QueryClientProvider client={client}><RouterProvider router={router}/></QueryClientProvider>,{container:document.getElementById('lajur-purchasing')!});
}
const at=()=>(router.state.location.pathname+router.state.location.search).slice(root.length);
/** The one visible Kembali. */
const back=async(href:string)=>{await waitFor(()=>{const seen=[...document.querySelectorAll<HTMLAnchorElement>('a')].filter(a=>/Kembali/.test(a.textContent??'')&&!a.hidden);expect(seen.map(a=>a.getAttribute('href'))).toEqual([root+href]);});return document.getElementById('page-back')!;};
it('list, picker, form: Batal and Kembali each go one step up and keep the filter',async()=>{
 const list='/retur?q=syn&per_page=50';mount(list);await userEvent.click(await screen.findByRole('link',{name:/Catat retur/}));
 await back(list);await userEvent.click(await screen.findByRole('link',{name:/TP-SYN/}));
 await screen.findByRole('button',{name:'Batal'});await back('/sumber/return');
 await userEvent.click(screen.getByRole('button',{name:'Batal'}));await screen.findByRole('link',{name:/TP-SYN/});expect(at()).toBe('/sumber/return');
 await userEvent.click(await back(list));await waitFor(()=>expect(at()).toBe(list));
});
it('the header on the form behaves like Batal',async()=>{
 mount('/retur?q=syn');await userEvent.click(await screen.findByRole('link',{name:/Catat retur/}));await userEvent.click(await screen.findByRole('link',{name:/TP-SYN/}));
 await screen.findByRole('button',{name:'Batal'});await userEvent.click(await back('/sumber/return'));await waitFor(()=>expect(at()).toBe('/sumber/return'));await back('/retur?q=syn');
});
it('a return opened from a bill cancels to that bill, whose Kembali is its list',async()=>{
 mount({pathname:'/dokumen/'+bill,state:{returnTo:'/tagihan?q=syn'}});await userEvent.click(await screen.findByRole('link',{name:'Catat retur'}));
 await screen.findByRole('button',{name:'Batal'});await back('/dokumen/'+bill);await userEvent.click(screen.getByRole('button',{name:'Batal'}));
 await screen.findByRole('link',{name:'Catat retur'});expect(at()).toBe('/dokumen/'+bill);await back('/tagihan?q=syn');
});
it.each([['/sumber/return',undefined,'/retur'],['/sumber/return','/sumber/return','/retur'],['/dokumen/'+bill,undefined,'/tagihan'],['/dokumen/'+bill,'/dokumen/'+bill,'/tagihan'],['/sumber/return','//evil.invalid','/retur']])('%s opened directly (state %s) returns to %s',async(pathname,returnTo,expected)=>{
 mount({pathname,state:returnTo?{returnTo}:null});await screen.findByRole('link',{name:/TP-SYN|Catat retur/});await back(expected);
});
