import {readFileSync} from 'node:fs';
import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,render,screen,waitFor} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {createMemoryRouter,RouterProvider} from 'react-router-dom';
import {PurchasingApplication} from './App';
import type {Session} from './api';
const shells=JSON.parse(readFileSync('src/purchasing/fixtures/server-shell.json','utf8')) as Record<string,string>;
const id=(n:number)=>n.toString(16).padStart(8,'0')+'-1111-4111-8111-111111111111';
const session:Session={api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Perusahaan sintetis',csrf_token:'c'.repeat(43),today:'2026-12-20',capabilities:{read:true,write:true}};
const reply=(v:unknown)=>new Response(JSON.stringify(v),{status:200,headers:{'Content-Type':'application/json'}});
const order=id(30),bill=id(31),allocation=id(32),advance=id(33),root='/pembelian/penyelesaian';
const detail=(kind:'allocation'|'advance')=>({summary:{document_id:kind==='allocation'?allocation:advance,event_id:id(40),revision:1,number:kind==='allocation'?'ADP-SYN':'UMP-SYN',kind,status:'active',date:'2026-12-01',order_id:order,order_number:'PO-SYN',amount_minor:'100',remaining_minor:'0',reference:'Contoh',invoice_id:kind==='allocation'?bill:null,invoice_number:kind==='allocation'?'TP-SYN':null},command:{source:{order:{document_id:order},advance:kind==='allocation'?{document_id:advance}:null},input:null},actions:{update:{allowed:true,reason:null},delete:{allowed:false,reason:'Contoh'}}});
let client:QueryClient;
afterEach(()=>{cleanup();client.clear();document.body.replaceChildren();vi.unstubAllGlobals();});
async function open(document_id:string,from?:string){
 vi.stubGlobal('matchMedia',vi.fn(()=>({matches:false,addEventListener:vi.fn(),removeEventListener:vi.fn()})));
 vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL)=>{const p=new URL(String(input),'https://fixture.invalid').pathname;
  if(p.endsWith('/bootstrap'))return reply(session);if(p.endsWith('/history'))return reply({items:[],pagination:{page:1,per_page:20,more:false,total:0}});
  if(p.endsWith('/documents/'+allocation))return reply(detail('allocation'));if(p.endsWith('/documents/'+advance))return reply(detail('advance'));
  throw Error('Permintaan tak terduga '+p);}));
 document.body.innerHTML='<main id="main-content" tabindex="-1">'+shells.purchasing+'<div id="lajur-purchasing"></div></main>';
 client=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0}}});
 const at='/dp/dokumen/'+document_id+(from===undefined?'':'?'+new URLSearchParams({from}));
 render(<QueryClientProvider client={client}><RouterProvider router={createMemoryRouter([{path:'*',element:<PurchasingApplication/>}],{initialEntries:[at]})}/></QueryClientProvider>,{container:document.getElementById('lajur-purchasing')!});
 await screen.findByRole('link',{name:'Ubah'});
}
const back=()=>document.getElementById('page-back')!.getAttribute('href');
it.each([allocation,advance])('a document opened from a bill returns to its DP trail',async doc=>{
 await open(doc,'/dokumen/'+bill+'#jejak-dp');await waitFor(()=>expect(back()).toBe(root+'/dokumen/'+bill+'#jejak-dp'));
 expect(screen.getByRole('link',{name:'Ubah'}).getAttribute('href')).toContain('from=');
});
it('the advance opened from its allocation keeps the bill',async()=>{
 await open(allocation,'/dokumen/'+bill+'#jejak-dp');
 const link=await screen.findByRole('link',{name:'UMP-SYN'});expect(new URL(link.getAttribute('href')!,'https://x.invalid').searchParams.get('from')).toBe('/dokumen/'+bill+'#jejak-dp');
});
it.each([undefined,'//evil.invalid/x','https://evil.invalid','/logout'])('without a valid origin (%s) it returns to the order',async from=>{
 await open(allocation,from);await waitFor(()=>expect(back()).toBe('/pembelian/dokumen/'+order));
});
