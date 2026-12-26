import {beforeEach,describe,it,expect,vi} from 'vitest';
import {render,screen,waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {createMemoryRouter,RouterProvider} from 'react-router-dom';
import {DocumentForm} from './DocumentForm';
import type {Choice} from '../components/SearchSelect';
import {pending,type Kind,type Schema,type Session,type Source,type Stored} from './api';
const id=(n:number)=>'20000000-0000-4000-8000-'+String(n).padStart(12,'0');
const session:Session={api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Perusahaan Contoh',csrf_token:'x'.repeat(48),today:'2027-01-13',capabilities:{read:true,write:true}};
const receipt:Source={kind:'receipt',document_id:id(3),version_id:id(4),revision:1,number:'TRM-2026-000001',supplier:{value:id(5),label:'Pemasok Contoh'},warehouse:{value:id(6),label:'Gudang Contoh'},received_on:'2026-12-28',recognized_on:'2026-12-28',source_on:'2026-12-28',available_minor:'1500000000',can_create:true,hold_reason:null,items:[{order_item_id:id(7),label:'Barang Contoh',unit:'karung',base_unit:'kg',quantity:'60',remaining:'60',value_minor:'1500000000'}]};
let mode='ok';let calls:{path:string;body:Schema['PurchaseCommand'];headers:Record<string,string>}[]=[];
let oldResolve:((r:Response)=>void)|undefined;
const response=(body:Schema['PurchaseCommand'])=>({fingerprint:'e'.repeat(64),items:body.input&&body.input.kind!=='refund'?body.input.items.map(i=>({order_item_id:i.order_item_id,label:'Barang Contoh',unit:'karung',quantity:i.quantity,base_quantity:'1000',remaining_after:'20',value_minor:'1000000000'})):[],total_minor:'1000000000',journal:[],message:body.kind==='invoice'?'Stok tidak bertambah lagi.':body.kind==='return'?'Kredit pemasok terpisah; kas dan utang asal tetap.':'Refund mengurangi kredit pemasok; bukan pendapatan.'});
beforeEach(()=>{
 mode='ok';calls=[];oldResolve=undefined;sessionStorage.clear();vi.stubGlobal('confirm',vi.fn(()=>false));
 vi.stubGlobal('fetch',vi.fn(async(url:string,init:RequestInit)=>{
  const path=String(url),body=JSON.parse(String(init.body)) as Schema['PurchaseCommand'];calls.push({path,body,headers:init.headers as Record<string,string>});
  if(path.endsWith('/preview')){
   if(mode==='delay'&&body.input&&body.input.kind!=='refund'&&body.input.items[0].quantity==='40')return new Promise<Response>(r=>{oldResolve=r;});
   if(mode==='preview-fail')return Response.json({code:'conflict',message:'Sumber sudah berubah.',fields:[],request_id:body.request_id},{status:409});
   return Response.json(response(body));
  }
  if(path.endsWith('/commands')){
   if(mode==='unknown')throw new TypeError('lost ACK');
   if(mode==='reject')return Response.json({code:'conflict',message:'Versi berubah.',fields:[],request_id:body.request_id},{status:409});
   return Response.json({document_id:body.document_id,event_id:body.event_id,revision:body.revision+1,number:'TP-2027-000001',replayed:false},{status:201});
  }
  throw new Error('Unexpected API path '+path);
 }));
});
function setup(kind:Kind='invoice',source?:Source,stored?:Stored,action?:'update'|'delete',initial?:Stored['input'],defaultAccount?:Choice){
 source??={...receipt,kind:kind==='invoice'?'receipt':kind==='return'?'invoice':'return',source_on:kind==='invoice'?receipt.source_on:'2027-01-12'};
 const uncertain=vi.fn(),lost=vi.fn(),cancel=vi.fn(),applied=vi.fn();const user=userEvent.setup();
 const cache=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0},mutations:{retry:false}}});
 const router=createMemoryRouter([{path:'/new',element:<DocumentForm session={session} kind={kind} source={source} stored={stored} action={action} initial={initial} defaultAccount={defaultAccount}
  loadAccounts={async()=>({items:[{value:kind==='invoice'?'2110':kind==='return'?'1190':'1101',label:'Akun Contoh'}],page:1,more:false})}
  onCancel={cancel} onUncertain={uncertain} onAccessLost={lost} onApplied={r=>{applied(r);void router.navigate('/done');}}/>},{path:'/done',element:<h1>Detail tersimpan</h1>},{path:'/previous',element:<h1>Daftar sebelumnya</h1>}],{initialEntries:['/previous','/new'],initialIndex:1});
 render(<QueryClientProvider client={cache}><RouterProvider router={router}/></QueryClientProvider>);
 return {user,uncertain,lost,cancel,applied,router};
}
async function fill(user:ReturnType<typeof userEvent.setup>,kind:Kind='invoice'){
 await user.click(screen.getByRole('combobox'));await user.click(await screen.findByRole('option',{name:'Akun Contoh'}));
 if(kind==='invoice'){await user.type(screen.getByRole('textbox',{name:'Nomor faktur pemasok'}),'INV-Contoh');await user.clear(screen.getByRole('textbox',{name:'Jumlah Barang Contoh'}));await user.type(screen.getByRole('textbox',{name:'Jumlah Barang Contoh'}),'40');}
 else if(kind==='return')await user.type(screen.getByRole('textbox',{name:'Jumlah Barang Contoh'}),'10');
 else await user.type(screen.getByRole('textbox',{name:'Jumlah diterima (Rp)'}),'1000000');
 await waitFor(()=>expect(screen.getByRole('button',{name:/^Simpan /})).toBeEnabled(),{timeout:2500});
}
describe('Purchasing form contract — mocked HTTP, not PostgreSQL proof',()=>{
 it('duplicate opens a new unsaved document with copied items; Batal has no write',async()=>{
  const initial:Schema['InvoiceInput']={kind:'invoice',invoice_on:session.today,due_on:null,vendor_number:'',payable_account:'2110',reference:'Salinan contoh',items:[{order_item_id:id(7),quantity:'12'}]};
  const{user,cancel}=setup('invoice',undefined,undefined,undefined,initial);
  expect(screen.getByRole('textbox',{name:'Jumlah Barang Contoh'})).toHaveValue('12');expect(screen.getByRole('textbox',{name:'Nomor faktur pemasok'})).toHaveValue('');
  expect(calls).toHaveLength(0);await user.click(screen.getByRole('button',{name:'Batal'}));expect(cancel).toHaveBeenCalledOnce();expect(calls).toHaveLength(0);
 });
 it('duplicate saves as create revision zero with fresh document/event/request identifiers',async()=>{
  const initial:Schema['InvoiceInput']={kind:'invoice',invoice_on:session.today,due_on:null,vendor_number:'',payable_account:'2110',reference:'Salinan contoh',items:[{order_item_id:id(7),quantity:'12'}]};
  const{user}=setup('invoice',undefined,undefined,undefined,initial);await user.type(screen.getByRole('textbox',{name:'Nomor faktur pemasok'}),'INV-BARU');await waitFor(()=>expect(screen.getByRole('button',{name:'Simpan tagihan'})).toBeEnabled(),{timeout:2500});
  await user.click(screen.getByRole('button',{name:'Simpan tagihan'}));await screen.findByRole('heading',{name:'Detail tersimpan'});
  const body=calls.find(c=>c.path.endsWith('/commands'))!.body;expect(body).toMatchObject({action:'create',revision:0,input:{vendor_number:'INV-BARU',items:[{quantity:'12'}]}});
  expect(new Set([body.document_id,body.event_id,body.request_id]).size).toBe(3);expect(body.document_id).not.toBe(receipt.document_id);
 });
 it('keeps source dates and saves invoice once without client price/stock or tax authority',async()=>{
  const{user}=setup();await fill(user);expect(screen.getAllByText('28-12-2026').length).toBeGreaterThan(0);expect(calls.filter(c=>c.path.endsWith('/commands'))).toHaveLength(0);
  await user.dblClick(screen.getByRole('button',{name:'Simpan tagihan'}));await screen.findByRole('heading',{name:'Detail tersimpan'});
  const saves=calls.filter(c=>c.path.endsWith('/commands'));expect(saves).toHaveLength(1);const sent=saves[0];
  expect(sent.path).toBe('/api/v1/purchasing/settlements/commands');expect(sent.body.fingerprint).toBe('e'.repeat(64));expect(sent.body.source.version_id).toBe(receipt.version_id);
  expect(sent.body.input).toMatchObject({kind:'invoice',invoice_on:'2027-01-13',items:[{order_item_id:id(7),quantity:'40'}]});
  expect(sent.body.input).not.toHaveProperty('price');expect(sent.body.input).not.toHaveProperty('ppn');expect(sent.headers['X-Lajur-Company']).toBe(session.company_id);expect(sent.headers['X-CSRF-Token']).toBe(session.csrf_token);expect(pending(session)).toBeNull();
 });
 it('starts from the mapped payable account and refuses an unreadable due date instead of dropping it',async()=>{
  const{user}=setup('invoice',undefined,undefined,undefined,undefined,{value:'2100',label:'2100 · Utang Usaha'});
  expect(screen.getByRole('combobox')).toHaveValue('2100 · Utang Usaha');expect(screen.getByRole('textbox',{name:'Tanggal faktur pemasok'})).toHaveValue('13-01-2027');
  await user.type(screen.getByRole('textbox',{name:'Nomor faktur pemasok'}),'INV-1');const save=screen.getByRole('button',{name:'Simpan tagihan'}),due=screen.getByRole('textbox',{name:'Jatuh tempo (opsional)'});
  await waitFor(()=>expect(save).toBeEnabled(),{timeout:2500});expect(calls.at(-1)!.body.input).toMatchObject({payable_account:'2100',due_on:null});
  await user.type(due,'31-02-2027');await waitFor(()=>expect(save).toBeDisabled());expect(screen.getByRole('alert')).toHaveTextContent('Gunakan tanggal-bulan-tahun');
  await user.clear(due);await user.type(due,'12-02-2027');await waitFor(()=>expect(save).toBeEnabled(),{timeout:2500});expect(calls.at(-1)!.body.input).toMatchObject({due_on:'2027-02-12'});
 });
 it('return is its own intent and never emits an implicit refund/payment',async()=>{
  const{user}=setup('return');await fill(user,'return');expect(screen.getByText('Kredit pemasok terpisah; kas dan utang asal tetap.')).toBeVisible();await user.click(screen.getByRole('button',{name:'Simpan retur'}));await screen.findByRole('heading',{name:'Detail tersimpan'});
  const saves=calls.filter(c=>c.path.endsWith('/commands'));expect(saves).toHaveLength(1);expect(saves[0].body.kind).toBe('return');expect(saves[0].body.input).not.toHaveProperty('cash_account');
 });
 it('uses the actual direct invoice identity and displays frozen source VAT without sending client tax',async()=>{
  const source:Source={...receipt,kind:'direct_invoice',document_id:id(3),version_id:id(3),items:[{...receipt.items[0],tax:{treatment:'masukan',label:'PPN sumber',rate:'11',net_minor:'10000000',vat_minor:'1100000',gross_minor:'11100000',reference:'Bukti sumber'}}]};
  const{user}=setup('return',source);expect(screen.getByText(/Snapshot PPN faktur asal/)).toHaveTextContent('PPN Masukan terpisah');
  await fill(user,'return');await user.click(screen.getByRole('button',{name:'Simpan retur'}));await screen.findByRole('heading',{name:'Detail tersimpan'});
  const saves=calls.filter(c=>c.path.endsWith('/commands'));expect(saves).toHaveLength(1);
  expect(saves[0].body.source).toEqual({kind:'direct_invoice',document_id:id(3),version_id:id(3),revision:1});
  expect(saves[0].body.input).not.toHaveProperty('tax');expect(saves[0].body.input).not.toHaveProperty('price');
 });
 it('cannot use a direct invoice as a receipt or a refund credit source',()=>{
  setup('refund',{...receipt,kind:'direct_invoice'});expect(screen.getByRole('alert')).toHaveTextContent('Jenis sumber tidak sesuai');expect(calls).toHaveLength(0);
 });
 it('refund explicitly records money received and has no stock item payload',async()=>{
  const{user}=setup('refund');await fill(user,'refund');await user.click(screen.getByRole('button',{name:'Simpan penerimaan refund'}));await screen.findByRole('heading',{name:'Detail tersimpan'});
  const body=calls.find(c=>c.path.endsWith('/commands'))!.body;expect(body.kind).toBe('refund');expect(body.input).toMatchObject({amount_minor:'100000000',cash_account:'1101'});expect(body.input).not.toHaveProperty('items');
 });
 it('late preview cannot restore Save for the previous input',async()=>{
  mode='delay';const{user}=setup();await user.click(screen.getByRole('combobox'));await user.click(await screen.findByRole('option',{name:'Akun Contoh'}));await user.type(screen.getByRole('textbox',{name:'Nomor faktur pemasok'}),'INV');
  const q=screen.getByRole('textbox',{name:'Jumlah Barang Contoh'});await user.clear(q);await user.type(q,'40');await waitFor(()=>expect(oldResolve).toBeTypeOf('function'));await user.clear(q);await user.type(q,'20');
  oldResolve!(Response.json({fingerprint:'a'.repeat(64),items:[],total_minor:'1',journal:[],message:'OLD PREVIEW'}));await waitFor(()=>expect(screen.getByRole('button',{name:'Simpan tagihan'})).toBeEnabled(),{timeout:2500});expect(screen.queryByText('OLD PREVIEW')).not.toBeInTheDocument();
 });
 it('unknown acknowledgement locks input and keeps the same request identity',async()=>{
  mode='unknown';const{user,uncertain}=setup();await fill(user);await user.click(screen.getByRole('button',{name:'Simpan tagihan'}));await waitFor(()=>expect(uncertain).toHaveBeenCalledOnce());
  expect(pending(session)?.request_id).toBe(calls.find(c=>c.path.endsWith('/commands'))!.body.request_id);expect(screen.getByRole('button',{name:'Simpan tagihan'})).toBeDisabled();expect(screen.getByRole('button',{name:'Batal'})).toBeDisabled();expect(calls.filter(c=>c.path.endsWith('/commands'))).toHaveLength(1);
 });
 it('definite rejection preserves input and never repeats POST',async()=>{
  mode='reject';const{user}=setup();await fill(user);await user.click(screen.getByRole('button',{name:'Simpan tagihan'}));await screen.findByText(/Versi berubah/);expect(screen.getByRole('textbox',{name:'Jumlah Barang Contoh'})).toHaveValue('40');expect(calls.filter(c=>c.path.endsWith('/commands'))).toHaveLength(1);expect(pending(session)).toBeNull();
 });
 it('Batal and cancelled browser Back write no financial document',async()=>{
  const{user,router,cancel}=setup();await fill(user);await user.click(screen.getByRole('button',{name:'Batal'}));expect(cancel).not.toHaveBeenCalled();await router.navigate(-1);await waitFor(()=>expect(router.state.location.pathname).toBe('/new'));expect(calls.filter(c=>c.path.endsWith('/commands'))).toHaveLength(0);
 });
 it('does not submit when pending status cannot be preserved',async()=>{
  const{user}=setup();await fill(user);const spy=vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new DOMException('blocked','SecurityError');});await user.click(screen.getByRole('button',{name:'Simpan tagihan'}));await screen.findByText(/Simpan belum dikirim/);expect(calls.filter(c=>c.path.endsWith('/commands'))).toHaveLength(0);spy.mockRestore();
 });
 it('storage cleanup failure after a verified ACK still opens the saved detail without repost',async()=>{
  const{user,uncertain}=setup();await fill(user);
  const spy=vi.spyOn(Storage.prototype,'removeItem').mockImplementation(()=>{throw new DOMException('blocked','SecurityError');});
  try{await user.click(screen.getByRole('button',{name:'Simpan tagihan'}));await screen.findByRole('heading',{name:'Detail tersimpan'});expect(uncertain).not.toHaveBeenCalled();expect(calls.filter(c=>c.path.endsWith('/commands'))).toHaveLength(1);}finally{spy.mockRestore();}
 });
 it('storage denied for both remember and cleanup keeps input and sends no POST',async()=>{
  const{user,uncertain}=setup();await fill(user);
  const fail=()=>{throw new DOMException('blocked','SecurityError');};
  const set=vi.spyOn(Storage.prototype,'setItem').mockImplementation(fail),remove=vi.spyOn(Storage.prototype,'removeItem').mockImplementation(fail);
  try{await user.click(screen.getByRole('button',{name:'Simpan tagihan'}));await screen.findByText(/Simpan belum dikirim/);expect(screen.getByRole('textbox',{name:'Jumlah Barang Contoh'})).toHaveValue('40');expect(uncertain).not.toHaveBeenCalled();expect(calls.filter(c=>c.path.endsWith('/commands'))).toHaveLength(0);}finally{set.mockRestore();remove.mockRestore();}
 });
 it('over-allocation and invalid precision keep Save disabled',async()=>{
  const{user}=setup();await fill(user);const q=screen.getByRole('textbox',{name:'Jumlah Barang Contoh'});for(const v of['61','1.0000001']){await user.clear(q);await user.type(q,v);await waitFor(()=>expect(screen.getByRole('button',{name:'Simpan tagihan'})).toBeDisabled());}expect(calls.filter(c=>c.path.endsWith('/commands'))).toHaveLength(0);
 });
 it('a source of the wrong type exposes no form or preview request',()=>{
  setup('invoice',{...receipt,kind:'return'});expect(screen.getByRole('alert')).toHaveTextContent('Jenis sumber tidak sesuai');expect(screen.queryByRole('button',{name:'Simpan tagihan'})).not.toBeInTheDocument();expect(calls).toHaveLength(0);
 });
});
