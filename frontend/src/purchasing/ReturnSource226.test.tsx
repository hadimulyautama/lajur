import {readFileSync} from 'node:fs';
import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {cleanup,render,screen,waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {createMemoryRouter,RouterProvider} from 'react-router-dom';
import {PurchasingApplication} from './App';
import {sourceDocumentPath} from './SourceDocument226';
import type {Schema,Session} from './api';
const shells=JSON.parse(readFileSync('src/purchasing/fixtures/server-shell.json','utf8')) as Record<string,string>;
const id=(n:number)=>n.toString(16).padStart(8,'0')+'-1111-4111-8111-111111111111';
const session:Session={api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Perusahaan sintetis',csrf_token:'c'.repeat(43),today:'2026-12-20',capabilities:{read:true,write:false}};
const reply=(v:unknown)=>new Response(JSON.stringify(v),{status:200,headers:{'Content-Type':'application/json'}});
let ownedClient:QueryClient|undefined;
const originalScrollIntoView=Object.getOwnPropertyDescriptor(HTMLElement.prototype,'scrollIntoView');
beforeEach(()=>{Object.defineProperty(HTMLElement.prototype,'scrollIntoView',{configurable:true,value:vi.fn()});});
afterEach(()=>{cleanup();if(originalScrollIntoView)Object.defineProperty(HTMLElement.prototype,'scrollIntoView',originalScrollIntoView);else delete (HTMLElement.prototype as {scrollIntoView?:unknown}).scrollIntoView;ownedClient?.clear();ownedClient=undefined;sessionStorage.clear();document.body.replaceChildren();vi.unstubAllGlobals();vi.restoreAllMocks();});
it.each([['direct_invoice',false,'/pembelian/tagihan/'],['asset_invoice',true,'/pembelian-aset/dokumen/']]as const)('Retur list/detail opens canonical %s purchase without a source lookup (mobile model=%s)',async(kind,mobile,prefix)=>{
 sessionStorage.clear();const calls:{path:string;method:string}[]=[];
 vi.stubGlobal('matchMedia',vi.fn(()=>({matches:mobile,addEventListener:vi.fn(),removeEventListener:vi.fn()})));
 const supplier={value:id(20),label:'Pemasok sintetis'};
 const source:Schema['PurchaseSource']={kind,document_id:id(21),version_id:id(22),revision:1,number:'INV-SYN',supplier,source_on:'2026-12-01',available_minor:'10000',warehouse:null,received_on:'2026-12-01',recognized_on:'2026-12-01',items:[{order_item_id:id(23),label:'Barang sumber',unit:'unit',base_unit:'unit',quantity:'1',remaining:'1',value_minor:'10000'}],can_create:true,hold_reason:null};
 const denied={allowed:false,reason:'Akses baca saja'};
 const detail:Schema['PurchaseDetail']={summary:{document_id:id(24),event_id:id(25),revision:1,number:'RET-SYN',kind:'return',status:'active',date:'2026-12-01',supplier,source_number:source.number,total_minor:'10000',remaining_minor:'10000',origin:'receipt',detail_path:'/pembelian/penyelesaian/dokumen/'+id(24),source:{kind,document_id:id(21)}},document:{document_id:id(24),event_id:id(25),revision:1,number:'RET-SYN',kind:'return',source,input:{kind:'return',returned_on:'2026-12-01',vendor_credit_account:'1200',reference:'Retur sintetis',items:[{order_item_id:id(23),quantity:'1'}]}},actions:{update:denied,delete:denied,duplicate:denied,create_return:denied,refund:denied,pay:denied},history:[],history_page:{page:1,per_page:20,more:false,total:0}};
 vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL,init?:RequestInit)=>{
  const path=String(input),u=new URL(path,'https://fixture.invalid');calls.push({path:u.pathname,method:init?.method??'GET'});
  if(u.pathname.endsWith('/bootstrap'))return reply(session);
  if(u.pathname.endsWith('/documents')){const page=Number(u.searchParams.get('page'))||1;return reply({items:[detail.summary],pagination:{page,per_page:Number(u.searchParams.get('per_page'))||20,total:page===1?1:51,more:false}});}
  if(u.pathname.endsWith('/documents/'+id(24)))return reply(detail);
  if(u.pathname.endsWith('/documents/'+id(24)+'/history'))return reply({items:[],pagination:{page:1,per_page:20,total:0,more:false}});
  throw Error('Unexpected fixture read '+path);
 }));
 document.body.innerHTML='<main id="main-content" tabindex="-1">'+shells.purchasing+'<div id="lajur-purchasing"></div></main>';
 const origin='/retur?q=fixture&page=2&per_page=50';const client=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0},mutations:{retry:false}}});ownedClient=client;
 const router=createMemoryRouter([{path:'*',element:<PurchasingApplication/>}],{initialEntries:[origin]});render(<QueryClientProvider client={client}><RouterProvider router={router}/></QueryClientProvider>,{container:document.getElementById('lajur-purchasing')!});
 const direct=await screen.findByRole('link',{name:'Buka tagihan asal INV-SYN'});expect(direct).toHaveAttribute('href',prefix+id(21)+(kind==='asset_invoice'?'?tab=tagihan':''));expect(direct.parentElement?.closest('a')).toBeNull();
 await userEvent.click(await screen.findByRole('link',{name:/RET-SYN/}));
 const link=await screen.findByRole('link',{name:'INV-SYN'});expect(link).toHaveAttribute('href',prefix+id(21)+(kind==='asset_invoice'?'?tab=tagihan':''));
 expect(screen.queryByRole('link',{name:'Ubah'})).not.toBeInTheDocument();expect(calls.filter(v=>v.path.endsWith('/documents/'+id(24)))).toHaveLength(1);expect(calls.some(v=>v.path.includes('/sources/'))).toBe(false);expect(calls.every(v=>v.method==='GET')).toBe(true);
 const back=document.querySelector<HTMLAnchorElement>('a.back-link');expect(back).toHaveAttribute('href',origin);await userEvent.click(back!);
 await screen.findByRole('link',{name:/RET-SYN/});await waitFor(()=>expect(router.state.location.pathname+router.state.location.search).toBe(origin));
});
it('source paths require a recognized canonical kind and UUID; source numbers cannot become paths',()=>{
 const source={kind:'invoice',document_id:id(21),number:'INV-SYN'}as Pick<Schema['PurchaseSource'],'kind'|'document_id'|'number'>;
 expect(sourceDocumentPath(source)).toBe('/pembelian/penyelesaian/dokumen/'+id(21));
 expect(sourceDocumentPath({...source,kind:'receipt'})).toBe('/pembelian/penerimaan/'+id(21));
 expect(sourceDocumentPath({...source,document_id:'INV-SYN'})).toBeNull();
 expect(sourceDocumentPath({...source,kind:'unknown' as Schema['PurchaseSource']['kind']})).toBeNull();
});
