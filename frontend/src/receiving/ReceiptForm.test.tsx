import {beforeEach,describe,it,expect,vi} from 'vitest';
import {render,screen,waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {createMemoryRouter,RouterProvider} from 'react-router-dom';
import {ReceiptForm} from './ReceiptForm';
import {COMMANDS,quantity,isZero,priceMinor,rupiah,returnPath,pending,type Schema,type Session} from './api';
const uuid=(n:number)=>'10000000-0000-4000-8000-'+String(n).padStart(12,'0');
const session:Session={api_version:'1',actor_id:uuid(1),company_id:uuid(2),company_name:'Perusahaan contoh',csrf_token:'a'.repeat(48),today:'2026-12-08',capabilities:{read:true,write:true}};
const order:Schema['Order']={summary:{id:uuid(3),revision:1,number:'PO-2026-1',date:'2026-12-01',supplier:{value:uuid(4),label:'Pemasok contoh'},status:'disetujui',can_receive:true,hold_reason:null},items:[{id:uuid(5),product_id:uuid(6),label:'Gabah',source_unit:'karung',base_unit:'kg',ratio_source:'1',ratio_base:'25',ordered:'100',received:'0',recognized:'0',remaining:'100',order_price_minor:'25000000',tax_mode:'tanpa_pajak'}]};
type Call={path:string;body:Schema['Command']|null;headers:Record<string,string>};
let calls:Call[]=[];let mode='ok';let resolveOld:((v:Response)=>void)|undefined;
const preview:Schema['Preview']={fingerprint:'f'.repeat(64),items:[{order_item_id:uuid(5),product_id:uuid(6),label:'Gabah',source_unit:'karung',base_unit:'kg',quantity:'60',base_quantity:'1500',remaining_after:'40',recognized_before:'0',value_minor:null}],total_minor:null,journal:[],message:'Hanya tiba fisik; belum ada stok buku atau jurnal.'};
beforeEach(()=>{
 calls=[];mode='ok';resolveOld=undefined;sessionStorage.clear();vi.stubGlobal('confirm',vi.fn(()=>false));
 vi.stubGlobal('fetch',vi.fn(async(url:string,init:RequestInit)=>{
  const path=String(url);const body=init.body?JSON.parse(String(init.body)):null;calls.push({path,body,headers:init.headers as Record<string,string>});
  if(path.includes('/choices'))return Response.json({items:[{value:uuid(7),label:'Gudang Utama'}],page:1,more:false,selected_extra:null});
  if(path.endsWith('/preview')){
   if(mode==='delay-first'&&body.input.items[0].quantity==='60')return new Promise<Response>(resolve=>{resolveOld=resolve;});
   return Response.json({...preview,items:preview.items.map(x=>({...x,quantity:body.input?.items[0].quantity??'0'}))});
  }
  if(path.endsWith(COMMANDS)){
   if(mode==='unknown')throw new TypeError('network lost');
   if(mode==='reject')return Response.json({code:'conflict',message:'Versi berubah.',fields:[],request_id:body.request_id},{status:409});
   return Response.json({receipt_id:body.receipt_id,event_id:body.event_id,revision:1,number:'TRM-2026-000001',replayed:false},{status:201});
  }
  throw new Error('Unexpected API request '+path);
 }));
});
function setup(){
 const uncertain=vi.fn(),lost=vi.fn();const user=userEvent.setup();const cache=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0},mutations:{retry:false}}});
 const router=createMemoryRouter([{path:"/new",element:<ReceiptForm session={session} order={order} onUncertain={uncertain} onAccessLost={lost}/>},{path:"/:id",element:<h1>Detail tersimpan</h1>}],{initialEntries:["/previous","/new"],initialIndex:1});
 render(<QueryClientProvider client={cache}><RouterProvider router={router}/></QueryClientProvider>);
 return {user,uncertain,lost,router};
}
async function fill(user:ReturnType<typeof userEvent.setup>){
 await user.click(screen.getByRole('combobox',{name:/Gudang penerima/}));await user.click(await screen.findByRole('option',{name:'Gudang Utama'}));await user.type(screen.getByRole('textbox',{name:'Jumlah tiba Gabah'}),'60');
 await waitFor(()=>expect(screen.getByRole('button',{name:'Simpan Penerimaan'})).toBeEnabled(),{timeout:2500});
}
describe('Penerimaan one-save contract',()=>{
 it('previews without writing then saves once with bound company, CSRF and fingerprint',async()=>{
  const{user}=setup();await fill(user);
  expect(calls.filter(x=>x.path.endsWith(COMMANDS))).toHaveLength(0);
  expect(screen.getByText('Hanya tiba fisik; belum ada stok buku atau jurnal.')).toBeVisible();
  await user.dblClick(screen.getByRole('button',{name:'Simpan Penerimaan'}));
  await screen.findByRole('heading',{name:'Detail tersimpan'});
  const saved=calls.filter(x=>x.path.endsWith(COMMANDS));expect(saved).toHaveLength(1);
  expect(saved[0].body?.fingerprint).toBe('f'.repeat(64));expect(saved[0].body?.input?.recognition).toBeNull();
  expect(saved[0].body?.input?.items).toEqual([{order_item_id:uuid(5),quantity:'60'}]);
  expect(saved[0].headers['X-Lajur-Company']).toBe(session.company_id);expect(saved[0].headers['X-CSRF-Token']).toBe(session.csrf_token);expect(pending(session)).toBeNull();
 });
 it('changing input immediately invalidates preview; a late response cannot restore old Save',async()=>{
  mode='delay-first';const{user}=setup();
  await user.click(screen.getByRole('combobox',{name:/Gudang penerima/}));await user.click(await screen.findByRole('option',{name:'Gudang Utama'}));
  const qty=screen.getByRole('textbox',{name:'Jumlah tiba Gabah'});await user.type(qty,'60');await waitFor(()=>expect(resolveOld).toBeTypeOf('function'));
  await user.clear(qty);await user.type(qty,'40');
  resolveOld!(Response.json({...preview,message:'OLD RESPONSE'}));
  await waitFor(()=>expect(screen.getByRole('button',{name:'Simpan Penerimaan'})).toBeEnabled(),{timeout:2500});
  expect(screen.queryByText('OLD RESPONSE')).not.toBeInTheDocument();
  await user.click(screen.getByRole('button',{name:'Simpan Penerimaan'}));await screen.findByRole('heading',{name:'Detail tersimpan'});
  expect(calls.find(x=>x.path.endsWith(COMMANDS))?.body?.input?.items[0].quantity).toBe('40');
 });
 it('keeps input after a definite rejection and does not repeat POST',async()=>{
  mode='reject';const{user}=setup();await fill(user);await user.click(screen.getByRole('button',{name:'Simpan Penerimaan'}));
  await screen.findByText(/Versi berubah/);expect(screen.getByRole('textbox',{name:'Jumlah tiba Gabah'})).toHaveValue('60');expect(pending(session)).toBeNull();expect(calls.filter(x=>x.path.endsWith(COMMANDS))).toHaveLength(1);
 });
 it('lost acknowledgement preserves request identity and blocks a second save or cancel',async()=>{
  mode='unknown';const{user,uncertain}=setup();await fill(user);await user.click(screen.getByRole('button',{name:'Simpan Penerimaan'}));
  await waitFor(()=>expect(uncertain).toHaveBeenCalledTimes(1));expect(pending(session)?.request_id).toBe(calls.find(x=>x.path.endsWith(COMMANDS))?.body?.request_id);
  expect(screen.getByRole('button',{name:'Simpan Penerimaan'})).toBeDisabled();expect(screen.getByRole('button',{name:'Batal'})).toBeDisabled();expect(calls.filter(x=>x.path.endsWith(COMMANDS))).toHaveLength(1);
 });
 it('suggests the order price only when no tax has to be judged',async()=>{
  const first=setup();await fill(first.user);await first.user.click(screen.getByRole('checkbox',{name:/Sekaligus catat/}));expect(screen.getByLabelText(/Biaya persediaan/)).toHaveValue('250000,00');
 });
 it('cancelled navigation does not write a receipt or create a pending request',async()=>{
  const{user}=setup();await fill(user);await user.click(screen.getByRole('button',{name:'Batal'}));
  expect(screen.getByRole('textbox',{name:'Jumlah tiba Gabah'})).toHaveValue('60');expect(calls.filter(x=>x.path.endsWith(COMMANDS))).toHaveLength(0);expect(pending(session)).toBeNull();
 });
 it('guards browser Back on dirty input and never sends a command',async()=>{
  const{user,router}=setup();await fill(user);
  await router.navigate(-1);
  await waitFor(()=>expect(confirm).toHaveBeenCalledTimes(1));
  expect(screen.getByRole('textbox',{name:'Jumlah tiba Gabah'})).toHaveValue('60');
  expect(router.state.location.pathname).toBe('/new');
  expect(calls.filter(x=>x.path.endsWith(COMMANDS))).toHaveLength(0);
  vi.mocked(confirm).mockReturnValueOnce(true);
  await router.navigate(-1);
  await screen.findByRole('heading',{name:'Detail tersimpan'});
  expect(router.state.location.pathname).toBe('/previous');
  expect(calls.filter(x=>x.path.endsWith(COMMANDS))).toHaveLength(0);
 });
 it('shows quantity field error before disabled Save can be pressed',async()=>{
  const{user}=setup();await fill(user);const qty=screen.getByRole('textbox',{name:'Jumlah tiba Gabah'});await user.clear(qty);await user.type(qty,'1.1234567');
  await screen.findByText('Maksimal enam angka desimal.');expect(screen.getByRole('button',{name:'Simpan Penerimaan'})).toBeDisabled();expect(calls.filter(x=>x.path.endsWith(COMMANDS))).toHaveLength(0);
 });
 it('does not post if browser request tracking cannot be stored',async()=>{
  const{user}=setup();await fill(user);
  const bad=vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new DOMException('blocked','SecurityError');});
  await user.click(screen.getByRole('button',{name:'Simpan Penerimaan'}));await screen.findByText(/Simpan belum dikirim/);expect(calls.filter(x=>x.path.endsWith(COMMANDS))).toHaveLength(0);bad.mockRestore();
 });
});
it('uses exact decimal strings and integer minor currency without binary rounding',()=>{
 expect(isZero('0,0')).toBe(true);expect(isZero('0.000000')).toBe(true);expect(isZero('0.0000001')).toBe(false);
 expect(returnPath('/?q=Gabah&page=2&per_page=10')).toBe('/?q=Gabah&page=2&per_page=10');expect(returnPath('//evil.test')).toBe('/');expect(returnPath('/orders?q=one')).toBe('/orders?q=one');
 expect(quantity('0,000001')).toBe('0.000001');expect(quantity('1.0000001')).toBeNull();expect(quantity('0')).toBeNull();
 expect(priceMinor('250000,50')).toBe('25000050');expect(priceMinor('0,005')).toBeNull();expect(priceMinor('0')).toBeNull();
 expect(rupiah('2500000000')).toBe('Rp25.000.000,00');
});
