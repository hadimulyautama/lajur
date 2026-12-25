import{beforeEach,it,expect,vi}from'vitest';
import{render,screen,waitFor}from'@testing-library/react';import userEvent from'@testing-library/user-event';
import{QueryClient,QueryClientProvider}from'@tanstack/react-query';import{createMemoryRouter,RouterProvider}from'react-router-dom';
import{AssetReceiptForm}from'./AssetReceiptForm';import*as api from'./assetReceiptApi';import type{Session}from'./api';
const id=(n:number)=>'49300000-0000-4000-8000-'+String(n).padStart(12,'0');
const session:Session={api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Contoh sintetis',csrf_token:'x'.repeat(48),today:'2026-12-25',capabilities:{read:true,write:true}};
const source:api.Context={company_id:id(2),document_id:id(3),receipt_id:id(4),number:'PB-SINTETIS493',supplier:'Pemasok rekaan',document_revision:2,receipt_revision:1,defaults_revision:3,controlled_on:'2026-12-24',advance_account:'1410',payable_account:'2100',recognized:false,invoiced:false,lines:[{id:id(5),label:'Mesin rekaan',quantity:'1',unit:'unit',estimate_minor:'600'}]};
const exact:api.Command={kind:api.KIND,company_id:id(2),request_id:id(6),document_id:id(3),receipt_id:id(4),document_revision:2,receipt_revision:1,defaults_revision:3,recognized_on:'2026-12-25',unbilled_account:'2190',accounts:[{line_id:id(5),asset_account:'1500'}],reference:'Dasar biaya sintetis',fingerprint:'a'.repeat(64)};
const impact:api.Preview={company_id:id(2),document_id:id(3),receipt_id:id(4),fingerprint:'a'.repeat(64),recognized_on:'2026-12-25',total_minor:'600',asset_count:1,journal:[{account:'1500',debit_minor:'600',credit_minor:'0'},{account:'2190',debit_minor:'0',credit_minor:'600'}]};
let calls:{path:string;body:unknown}[]=[];let recognized=false;let reject=false;
beforeEach(()=>{calls=[];recognized=false;reject=false;sessionStorage.clear();vi.stubGlobal('confirm',vi.fn(()=>false));vi.stubGlobal('fetch',vi.fn(async(url:string,init:RequestInit)=>{
 const path=String(url),body=init.body?JSON.parse(String(init.body)):null;calls.push({path,body});
 if(path.includes('/sources/'))return Response.json({...source,recognized});
 if(path.includes('/choices?'))return Response.json({items:path.includes('account_kind=asset')?[{value:'1500',label:'1500 · Mesin'}]:[{value:'2190',label:'2190 · Belum ditagih'}],page:1,more:false});
 if(path.endsWith('/preview'))return Response.json({...impact,recognized_on:(body as api.Command).recognized_on});
 if(path.endsWith('/commands')){if(reject)return Response.json({code:'conflict',message:'Sumber berubah, tidak disimpan.',fields:[],request_id:(body as api.Command).request_id},{status:409});throw new TypeError('connection lost after send');}
 throw Error('Unexpected '+path);
}));});
function setup(){const user=userEvent.setup(),cache=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0}}});const router=createMemoryRouter([{path:'/baru/asset_receipt/:sourceId',element:<AssetReceiptForm session={session} onAccessLost={vi.fn()}/>}],{initialEntries:['/baru/asset_receipt/'+id(3)]});render(<QueryClientProvider client={cache}><RouterProvider router={router}/></QueryClientProvider>);return user;}
it('new receipt form: previews native intent; double click sends one exact command and retains it on lost ACK',async()=>{
 const user=setup();await screen.findByText(/Pemasok rekaan/);
 await user.click(screen.getByRole('combobox',{name:'Kewajiban aset belum ditagih'}));await user.click(await screen.findByRole('option',{name:'2190 · Belum ditagih'}));
 await user.click(screen.getByRole('combobox',{name:'Akun aset · Mesin rekaan'}));await user.click(await screen.findByRole('option',{name:'1500 · Mesin'}));
 await user.type(screen.getByRole('textbox',{name:'Dasar verifikasi biaya'}),'Dasar biaya sintetis');
 await user.click(screen.getByRole('checkbox'));await waitFor(()=>expect(screen.getByRole('button',{name:'Simpan pengakuan serah terima'})).toBeEnabled(),{timeout:2500});
 expect(calls.filter(x=>x.path.endsWith('/commands'))).toHaveLength(0);await user.dblClick(screen.getByRole('button',{name:'Simpan pengakuan serah terima'}));
 await screen.findByRole('heading',{name:'Periksa pengakuan serah terima'});const writes=calls.filter(x=>x.path.endsWith('/commands'));expect(writes).toHaveLength(1);
 expect(writes[0].body).toEqual(api.pending(session));expect(writes[0].body).toMatchObject({...exact,recognized_on:source.controlled_on,request_id:expect.any(String)});
 expect(Object.keys(writes[0].body as object).sort()).toEqual(Object.keys(exact).sort());
});
it('new recovery: recognized source is not a nonce ACK; exact replay skips preview and preserves original dates/accounts/versions',async()=>{
 api.remember(session,exact);recognized=true;const user=setup();
 await user.click(screen.getByRole('button',{name:'Periksa hasil'}));await screen.findByText(/Untuk memastikan hasil permintaan ini/);
 expect(api.pending(session)).toEqual(exact);expect(calls.filter(x=>x.path.endsWith('/preview')||x.path.endsWith('/commands'))).toHaveLength(0);
 await user.click(screen.getByRole('button',{name:'Kirim ulang permintaan yang sama'}));await screen.findByText(/Hasil Simpan belum pasti/);
 expect(calls.filter(x=>x.path.endsWith('/commands')).map(x=>x.body)).toEqual([exact]);expect(calls.filter(x=>x.path.endsWith('/preview'))).toHaveLength(0);expect(api.pending(session)).toEqual(exact);
});
it('new recovery contract refuses company/account/price/actor injection without network or losing evidence',()=>{
 const fetch=vi.mocked(globalThis.fetch);for(const value of[{...exact,company_id:id(9)},{...exact,price_minor:'1'},{...exact,actor_id:id(1)},{...exact,accounts:[{line_id:id(5),asset_account:'2190'}]}])expect(api.valid(value,session)).toBe(false);
 expect(api.ackMatches(exact,{company_id:id(2),document_id:id(3),receipt_id:id(4),request_id:id(9)})).toBe(false);expect(fetch).not.toHaveBeenCalled();
});

it('new definite rollback response releases edit only for the same request; no automatic repost',async()=>{
 reject=true; const user=setup();await screen.findByText(/Pemasok rekaan/);
 await user.click(screen.getByRole('combobox',{name:'Kewajiban aset belum ditagih'}));await user.click(await screen.findByRole('option',{name:'2190 · Belum ditagih'}));
 await user.click(screen.getByRole('combobox',{name:'Akun aset · Mesin rekaan'}));await user.click(await screen.findByRole('option',{name:'1500 · Mesin'}));
 await user.type(screen.getByRole('textbox',{name:'Dasar verifikasi biaya'}),'Dasar biaya sintetis');
 await user.click(screen.getByRole('checkbox'));await waitFor(()=>expect(screen.getByRole('button',{name:'Simpan pengakuan serah terima'})).toBeEnabled(),{timeout:2500});

 await user.click(screen.getByRole('button',{name:'Simpan pengakuan serah terima'}));await screen.findByText('Sumber berubah, tidak disimpan.');expect(api.pending(session)).toBeNull();expect(screen.getByRole('textbox',{name:'Dasar verifikasi biaya'})).toHaveValue('Dasar biaya sintetis');expect(calls.filter(x=>x.path.endsWith('/commands'))).toHaveLength(1);
});
