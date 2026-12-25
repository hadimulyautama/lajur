import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest';
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {DirectGoodsForm} from './DirectGoodsForm';
import {ApiError,pending,type Schema,type Session,type WriteCommand} from './api';
const mocks=vi.hoisted(()=>({call:vi.fn(),release:vi.fn()}));
vi.mock('./api',async original=>({...await original<typeof import('./api')>(),call:(...args:unknown[])=>mocks.call(...args)}));
vi.mock('../components/useDocumentGuard',()=>({useDocumentGuard:()=>({cancel:()=>true,release:mocks.release})}));
vi.mock('../components/SearchSelect',()=>({
 ChoiceAccessChanged:class extends Error{},
 SearchSelect:({label,disabled,onChange,load}:{label:string;disabled?:boolean;onChange:(x:unknown)=>void;load:(q:string,p:number,s:AbortSignal)=>Promise<{items:unknown[]}>})=><button type="button" disabled={disabled} onClick={async()=>{const r=await load('',1,new AbortController().signal);onChange(r.items[0]??null);}}>Pilih {label}</button>
}));
const id=(n:number)=>n.toString(16).padStart(8,'0')+'-1111-4111-8111-111111111111';
const session:Session={api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Uji komponen sintetis',csrf_token:'c'.repeat(43),today:'2026-12-23',capabilities:{read:true,write:true}};
const supplier={value:id(20),label:'Pemasok uji'},cash={value:'1110',label:'Kas uji'};
const paid:Schema['DirectGoodsPaidAdvance']={source:{scope:'direct_goods_advance',document_id:id(21),version_id:id(22),revision:1},number:'DP-UJI',date:session.today,supplier,amount_minor:'200',allocated_minor:'0',remaining_minor:'200',advance_account:{value:'1180',label:'Uang muka pemasok'},source_path:'/pembelian/penyelesaian/uangsupplier/dokumen/'+id(21),label_origin:'current_company_master'};
const invoice={source:{scope:'direct_goods' as const,document_id:id(23),version_id:id(23),revision:1},number:'TAG-UJI',remaining_minor:'600'};
type DirectWrite=Extract<WriteCommand,{kind:'direct_goods_advance'|'direct_goods_allocation'}>;
let setupMissing=false,unknownWrite=false;
beforeEach(()=>{
 sessionStorage.clear();setupMissing=false;unknownWrite=false;mocks.call.mockReset();mocks.release.mockClear();
 mocks.call.mockImplementation(async(path:string,_s:unknown,_signal:unknown,body:unknown)=>{
  if(path==='/purchase-defaults')return setupMissing?{purchase_defaults:null,purchase_defaults_issue:'setup_required'}:{purchase_defaults:{company_id:session.company_id,revision:7,advance_account:{value:'1180',label:'Uang muka pemasok'},payable_account:{value:'2110',label:'Utang pemasok'}},purchase_defaults_issue:null};
  const page=(items:unknown[])=>({items,pagination:{page:1,per_page:20,total:items.length,more:false}});
  if(path.startsWith('/suppliers?'))return page([supplier]);
  if(path.startsWith('/accounts?'))return page([cash]);
  if(path.startsWith('/direct-goods-advances?'))return page([paid]);
  if(path.startsWith('/invoices?'))return page([{...invoice,source:{...invoice.source,scope:'asset_purchase',document_id:id(24),version_id:id(25)}},invoice]);
  const c=body as DirectWrite;
  if(path==='/preview')return {fingerprint:'a'.repeat(64),kind:c.kind,action:'create',date:c.input.date,supplier,amount_minor:c.input.amount_minor,cash_change_minor:c.kind==='direct_goods_advance'?'-200':'0',cash_effects:[],advance_effects:[],invoice_effects:[],journal:c.kind==='direct_goods_advance'?[{account:'1180',label:'Uang muka pemasok',debit_minor:'200',credit_minor:'0'},{account:'1110',label:'Kas uji',debit_minor:'0',credit_minor:'200'}]:[{account:'2110',label:'Utang pemasok',debit_minor:'200',credit_minor:'0'},{account:'1180',label:'Uang muka pemasok',debit_minor:'0',credit_minor:'200'}],reversal_journal:[],message:'Pratinjau fixture komponen, bukan posting database.'};
  if(path==='/commands'){
   if(unknownWrite)throw new ApiError({code:'write_unknown',message:'Hasil belum pasti',fields:[],request_id:c.request_id},503);
   return {document_id:c.document_id,event_id:c.event_id,revision:1,number:'DP-UJI',replayed:false};
  }
  throw Error('Unexpected unit fixture path: '+path);
 });
});
afterEach(()=>{cleanup();sessionStorage.clear();});
function mount(kind:Schema['DirectGoodsMoneyKind']){
 const applied=vi.fn(),uncertain=vi.fn(),access=vi.fn();
 const client=new QueryClient({defaultOptions:{queries:{retry:false},mutations:{retry:false}}});
 render(<QueryClientProvider client={client}><DirectGoodsForm session={session} kind={kind} onApplied={applied} onUncertain={uncertain} onAccessLost={access} onCancel={vi.fn()}/></QueryClientProvider>);
 return {applied,uncertain,access};
}
function fields(){
 fireEvent.change(screen.getByLabelText('Jumlah (Rp)'),{target:{value:'2'}});
 fireEvent.change(screen.getByLabelText('Referensi'),{target:{value:'UJI-KOMPONEN'}});
}
describe('New DirectGoodsForm403 component only (mocked API, not HTTP QA)',()=>{
 it('uses the actual company default revision and sends once after canonical preview',async()=>{
  const {applied}=mount('direct_goods_advance');
  await screen.findByText('Uang muka pemasok');
  fireEvent.click(screen.getByRole('button',{name:'Pilih Pemasok'}));
  fireEvent.click(screen.getByRole('button',{name:'Pilih Rekening pembayaran'}));fields();
  const submit=screen.getByRole('button',{name:'Simpan DP'});
  await waitFor(()=>expect(submit).toBeEnabled());
  fireEvent.click(submit);fireEvent.click(submit);
  await waitFor(()=>expect(applied).toHaveBeenCalledTimes(1));
  const writes=mocks.call.mock.calls.filter(x=>x[0]==='/commands');expect(writes).toHaveLength(1);
  const c=writes[0][3] as DirectWrite;
  expect(c.input).toEqual({supplier_id:supplier.value,date:session.today,amount_minor:'200',cash_account:'1110',reference:'UJI-KOMPONEN',default_revision:7});
  expect(c.fingerprint).toBe('a'.repeat(64));expect(new Set([c.request_id,c.event_id,c.document_id]).size).toBe(3);
  expect(c.input).not.toHaveProperty('advance_account');expect(c.input).not.toHaveProperty('order_id');
  expect(pending(session)).toBeNull();
 });
 it('holds creation when company defaults are absent rather than offering a manual DP account',async()=>{
  setupMissing=true;mount('direct_goods_advance');
  await screen.findByRole('alert');
  fireEvent.click(screen.getByRole('button',{name:'Pilih Pemasok'}));
  fireEvent.click(screen.getByRole('button',{name:'Pilih Rekening pembayaran'}));fields();
  expect(screen.getByRole('button',{name:'Simpan DP'})).toBeDisabled();
  expect(screen.queryByRole('button',{name:/Pilih.*akun.*DP/i})).toBeNull();
  expect(mocks.call.mock.calls.some(x=>x[0]==='/preview'||x[0]==='/commands')).toBe(false);
 });
 it('uses typed paid source/invoice, no cash input, and holds the same uncertain request',async()=>{
  unknownWrite=true;const {uncertain}=mount('direct_goods_allocation');
  expect(screen.queryByRole('button',{name:'Pilih Rekening pembayaran'})).toBeNull();
  fireEvent.click(screen.getByRole('button',{name:'Pilih Pemasok'}));
  await waitFor(()=>expect(screen.getByRole('button',{name:'Pilih DP yang sudah dibayar'})).toBeEnabled());
  fireEvent.click(screen.getByRole('button',{name:'Pilih DP yang sudah dibayar'}));
  fireEvent.click(screen.getByRole('button',{name:'Pilih Tagihan pembelian'}));fields();
  const submit=screen.getByRole('button',{name:'Simpan Alokasi'});
  await waitFor(()=>expect(submit).toBeEnabled());fireEvent.click(submit);
  await waitFor(()=>expect(uncertain).toHaveBeenCalledTimes(1));
  const writes=mocks.call.mock.calls.filter(x=>x[0]==='/commands');expect(writes).toHaveLength(1);
  const c=writes[0][3] as DirectWrite;
  expect(c.input).toEqual({advance:{document_id:id(21),version_id:id(22),revision:1},invoice:invoice.source,date:session.today,amount_minor:'200',reference:'UJI-KOMPONEN'});
  expect(c.input).not.toHaveProperty('cash_account');expect(c.input).not.toHaveProperty('order_id');
  expect(pending(session)).toMatchObject({command:c,request_id:c.request_id,event_id:c.event_id,document_id:c.document_id});
  expect(screen.getByRole('button',{name:'Menyimpan…'})).toBeDisabled();
  expect(mocks.call.mock.calls.some(x=>x[0]==='/purchase-defaults')).toBe(false);
 });
});
