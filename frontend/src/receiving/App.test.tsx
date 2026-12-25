import {beforeEach,describe,expect,it,vi} from 'vitest';
import {render,screen,within} from '@testing-library/react';
import {ReceivingRoot,client} from './App';
const id=(n:number)=>'10000000-0000-4000-8000-'+String(n).padStart(12,'0');
const supplier={value:id(4),label:'Pemasok contoh'},page={page:1,per_page:20,more:false,total:1};
const item={id:id(5),product_id:id(6),label:'Gabah',source_unit:'karung',base_unit:'kg',ratio_source:'1',ratio_base:'25',ordered:'100',received:'60.5',recognized:'60.5',remaining:'39.5',order_price_minor:'25000000',tax_mode:'tanpa_pajak'};
const summary={id:id(3),revision:1,number:'PB-1',date:'2026-12-01',supplier,status:'disetujui',can_receive:true,hold_reason:null as string|null};
const receipt={id:id(7),event_id:id(8),revision:1,number:'TRM-1',order_id:id(3),order_number:'PB-1',supplier,warehouse:{value:id(9),label:'Gudang'},received_on:'2026-12-02',control_on:'2026-12-02',status:'recognized',total_minor:'1512500000'};
const bill=(n:number,source:string)=>({document_id:id(n),event_id:id(n+50),revision:1,number:'TP-'+n,kind:'invoice',status:'active',date:'2026-12-03',supplier,source_number:source,total_minor:'1512500000',remaining_minor:'0',origin:'receipt',detail_path:'/pembelian/penyelesaian/dokumen/'+id(n)});
let calls:string[]=[],order=summary;
beforeEach(()=>{
 calls=[];order=summary;client.clear();sessionStorage.clear();vi.stubGlobal('matchMedia',()=>({matches:false,addEventListener(){},removeEventListener(){}}));window.scrollTo=vi.fn();Element.prototype.scrollTo=vi.fn() as never;
 document.body.innerHTML='<main id="main-content"><section data-purchase-shell><ol id="page-breadcrumb"></ol><a id="page-back" class="page-back" href="/pembelian">Kembali</a><a data-purchase-stage="penerimaan" href="/pembelian/penerimaan">Penerimaan</a></section><div id="lajur-receiving" data-settlements="1"></div></main>';
 vi.stubGlobal('fetch',vi.fn(async(url:string)=>{calls.push(url);const p=url.split('?')[0];
  if(p.endsWith('/bootstrap'))return Response.json({api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Contoh',csrf_token:'a'.repeat(48),today:'2026-12-08',capabilities:{read:true,write:true}});
  if(p==='/api/v1/purchasing/documents')return Response.json({items:[{id:id(3),kind:'pesanan',number:'PB-1',revision:1,date:'2026-12-01',supplier,total_minor:'2500000000',tax_undetermined:false,status:'diterima_sebagian'}],pagination:page});
  if(p.endsWith('/orders/'+id(3)+'/invoices'))return Response.json({items:[{document_id:id(20)},{document_id:id(21)}],pagination:page});
  if(p.endsWith('/orders/'+id(3)))return Response.json({summary:order,items:[item]});
  if(p.endsWith('/history'))return Response.json({items:[{event_id:id(8),revision:1,action:'receive',actor_id:id(1),actor_label:'staf@contoh.test',recorded_at:'2026-12-25T18:02:00Z',reason:'',journal_ids:[],stock_document_ids:[id(30)]}],pagination:page});
  if(p.endsWith('/receipts/'+id(7)))return Response.json({summary:receipt,input:{warehouse_id:id(9),received_on:'2026-12-02',delivery_number:'',reference:'',items:[{order_item_id:id(5),quantity:'60.5'}],recognition:null},actions:{update:false,delete:false,recognize:false,hold_reason:null},history:[],history_page:page});
  if(p.includes('/settlements/sources/'))return Response.json({available_minor:'0',can_create:false,hold_reason:'Sudah ditagih seluruhnya.'});
  if(p.endsWith('/documents/'+id(20)))return Response.json({summary:bill(20,'TRM-1')});
  if(p.endsWith('/documents/'+id(21)))return Response.json({summary:bill(21,'TRM-9')});
  throw new Error('Unexpected '+url);
 }));
});
const open=(path:string)=>{history.replaceState(null,'','/pembelian/penerimaan'+path);render(<ReceivingRoot/>,{container:document.getElementById('lajur-receiving')!});};
const backs=()=>[...document.querySelectorAll<HTMLElement>('.back-link,.page-back')].filter(x=>!x.hidden);
describe('goods receipts',()=>{
 it('offers only orders that still wait for goods, with one Back',async()=>{
  open('/orders');const row=await screen.findByRole('link',{name:/PB-1/});expect(row).toHaveAttribute('href','/pembelian/penerimaan/new/'+id(3));expect(screen.getByText('Diterima sebagian')).toBeInTheDocument();
  expect(calls.find(x=>x.startsWith('/api/v1/purchasing/documents?'))).toContain('kind=pesanan&status=perlu_diterima');expect(backs()).toHaveLength(1);
 });
 it('leads a finished order to its own page instead of a form',async()=>{
  order={...summary,can_receive:false,hold_reason:'Seluruh jumlah Pesanan sudah diterima.'};open('/new/'+id(3));
  expect(await screen.findByRole('link',{name:'Buka PB-1'})).toHaveAttribute('href','/pembelian/dokumen/'+id(3));expect(screen.queryByRole('button',{name:/Simpan/})).toBeNull();expect(backs()).toHaveLength(1);
 });
 it('sums ordered, received and remaining, and links only its own bill',async()=>{
  open('/'+id(7));expect(await screen.findByRole('link',{name:'TP-20'})).toHaveAttribute('href','/pembelian/penyelesaian/dokumen/'+id(20));expect(screen.queryByText('TP-21')).toBeNull();
  expect(within(screen.getByRole('row',{name:/Gabah/})).getAllByRole('cell').map(x=>x.textContent)).toEqual(['60,5 karung','100 karung','60,5 karung','39,5 karung']);
  expect(screen.getByText('Versi 1 · Diterima')).toBeInTheDocument();expect(screen.getByText(/26-12-2026 01:02 WIB/)).toBeInTheDocument();expect(backs()).toHaveLength(1);
 });
});
