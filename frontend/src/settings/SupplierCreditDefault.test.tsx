// @vitest-environment jsdom
import {beforeEach,afterEach,it,expect,vi} from 'vitest';
import {render,screen,cleanup} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {SupplierCreditDefaultWorkspace} from './SupplierCreditDefault';
import {checkedCredit,pendingCredit} from './creditDefaultApi';
import type {Session} from '../supplier-money/api';
const s:Session={api_version:'1',actor_id:'11111111-1111-4111-8111-111111111111',company_id:'22222222-2222-4222-8222-222222222222',company_name:'Perusahaan Uji',csrf_token:'x'.repeat(43),today:'2026-12-24',capabilities:{read:true,write:true}};
const none={company_id:s.company_id,revision:0,account:null,valid:false,issue:'setup_required'},account={value:'1190',label:'1190 · Piutang Retur Pemasok'};
const reply=(v:unknown,status=200)=>new Response(JSON.stringify(v),{status,headers:{'Content-Type':'application/json'}});
let cache:QueryClient,stored:unknown,sent:Record<string,unknown>[],choices:string[],onSave:(p:Record<string,unknown>)=>Response|Promise<Response>;
beforeEach(()=>{
 sessionStorage.clear();stored=none;sent=[];choices=[];cache=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:Infinity}}});
 onSave=p=>{stored={company_id:s.company_id,revision:1,account,valid:true,issue:null};return reply({company_id:s.company_id,request_id:p.request_id,revision:1});};
 vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL,init?:RequestInit)=>{
  const url=new URL(String(input),'https://uji.invalid');
  if(url.pathname.endsWith('/supplier-money/supplier-credit-default'))return reply(stored);
  if(url.pathname.endsWith('/settlements/choices')){choices.push(url.searchParams.get('kind')!);return reply({items:[account],page:1,more:false});}
  if(url.pathname.endsWith('/supplier-money/commands')){const p=JSON.parse(String(init!.body));sent.push(p);return onSave(p);}
  throw Error('Permintaan tak terduga '+url.pathname);
 }));
});
afterEach(()=>{cleanup();cache.clear();vi.unstubAllGlobals();});
const mount=()=>render(<QueryClientProvider client={cache}><SupplierCreditDefaultWorkspace session={s}/></QueryClientProvider>);
const save=()=>screen.getByRole('button',{name:'Simpan akun kredit'});
async function fill(){
 await userEvent.click(await screen.findByRole('combobox',{name:/Akun kredit pemasok/}));await userEvent.click(await screen.findByText(account.label));
 await userEvent.type(screen.getByLabelText('Alasan pemilihan'),'Untuk retur');
}
it('starts empty, offers only the official return accounts and rereads after a confirmed save',async()=>{
 mount();await screen.findByText('Belum ditetapkan.');expect(save()).toBeDisabled();
 await fill();await userEvent.click(save());await screen.findByText('Akun kredit pemasok tersimpan.');
 expect(new Set(choices)).toEqual(new Set(['vendor_credit_account']));
 expect(sent).toEqual([{company_id:s.company_id,request_id:expect.any(String),kind:'supplier_credit_default',base_revision:0,credit_account:'1190',reason:'Untuk retur'}]);
 expect(await screen.findByText('Tersimpan: '+account.label)).toBeTruthy();expect(pendingCredit(s)).toBeNull();
});
it('an unknown result keeps the same request for the retry',async()=>{
 const done=onSave;onSave=()=>{onSave=done;throw new TypeError('putus');};
 mount();await fill();await userEvent.click(save());
 await userEvent.click(await screen.findByRole('button',{name:'Periksa / kirim ulang akun yang sama'}));
 await screen.findByText('Akun kredit pemasok tersimpan.');expect(sent).toHaveLength(2);expect(sent[1]).toEqual(sent[0]);
});
it('an account that no longer qualifies is reported and not reused',async()=>{
 stored={company_id:s.company_id,revision:2,account,valid:false,issue:'inactive'};mount();
 expect(await screen.findByRole('alert')).toHaveTextContent('sudah nonaktif');expect(screen.getByRole('combobox',{name:/Akun kredit pemasok/})).toHaveValue('');
});
it('a reply for another company or without an account is rejected',()=>{
 expect(()=>checkedCredit({...none,company_id:s.actor_id},s)).toThrow();expect(()=>checkedCredit({...none,revision:1},s)).toThrow();expect(checkedCredit(none,s)).toEqual(none);
});
