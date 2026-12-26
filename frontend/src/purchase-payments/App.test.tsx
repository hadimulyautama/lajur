import {render,screen,cleanup} from '@testing-library/react';
import {afterEach,expect,it,vi} from 'vitest';
import type {Source} from './App';
const id=(n:number)=>n.toString(16).padStart(8,'0')+'-1111-4111-8111-111111111111';
let company=10;
const payments={id:id(3),scope:'goods_order',kind:'pesanan',number:'PO-1',status:'disetujui',supplier:{value:id(4),label:'Contoh'},advance_minor:'3000000',allocated_minor:'2000000',refunded_minor:'0',advance_remaining_minor:'1000000',invoiced:true,gross_minor:'6000000',paid_minor:'1000000',payable_minor:'3000000'};
const page=(items:unknown[])=>({items,pagination:{page:1,per_page:100,more:false,total:items.length}});
const invoice={source:{scope:'direct_goods',document_id:id(3),version_id:id(3),revision:1},number:'PB-1',date:'2026-12-01',supplier:{value:id(4),label:'Contoh'},gross_minor:'6000000',paid_minor:'1000000',allocated_minor:'2000000',remaining_minor:'3000000',payable_account:{value:'2110',label:'Utang'},source_path:'/x'};
async function mount(source:Partial<Source>,replies:Record<string,unknown>){
 const session={actor_id:id(1),company_id:id(company++),csrf_token:'x',today:'2026-12-25',capabilities:{read:true,write:true}};
 vi.stubGlobal('matchMedia',()=>({matches:false,addEventListener:()=>{},removeEventListener:()=>{}}));
 vi.stubGlobal('fetch',vi.fn(async(url:string)=>{const key=Object.keys(replies).find(v=>url.includes(v));const value=url.endsWith('/bootstrap')?session:key?replies[key]:page([]);return new Response(JSON.stringify(value),{status:200});}));
 vi.resetModules();const {PurchasePaymentsRoot}=await import('./App');
 render(<PurchasePaymentsRoot source={{kind:'order',id:id(3),supplier:id(4),number:'PB-1',writable:true,...source}}/>);
}
const fact=(label:string)=>screen.getByText(label).nextElementSibling?.textContent;
const links=()=>screen.getAllByRole('link').map(v=>v.textContent);
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
const receiving=(received:string,remaining:string)=>({summary:{id:id(3),can_receive:remaining!=='0'},items:[{id:id(8),label:'Gabah',source_unit:'kg',ordered:'100',received,recognized:received,remaining}]});
const receipt={id:id(6),number:'PN-1',received_on:'2026-12-20',status:'recognized'};
const bill={document_id:id(7),number:'TG-1',date:'2026-12-21',gross_minor:'6000000',remaining_minor:'3000000'};
const none={...payments,advance_minor:'0',allocated_minor:'0',advance_remaining_minor:'0',invoiced:false,gross_minor:'0',paid_minor:'0',payable_minor:'0'};
const goods={receiving:true,total:'9000000'};
it('an order shows its value, advance, goods and invoice in one summary',async()=>{
 await mount(goods,{'/payments?':payments,'/receipts?':page([receipt]),'/invoices?':page([bill]),['/receiving/orders/']:receiving('40','60')});
 expect(await screen.findByText('Diterima sebagian')).toBeVisible();
 expect([fact('Total pesanan'),fact('DP'),fact('Penerimaan barang'),fact('Tagihan')]).toEqual(['Rp90.000,00','Rp30.000,00Sisa Rp10.000,00','Diterima sebagian40 dari 100 kg','Rp60.000,00Sisa utang Rp30.000,00']);
 expect(links().slice(0,6)).toEqual(['Alokasikan DP','Terima sisa DP','Tambah DP','Terima Barang','PN-1','TG-1']);
 expect(screen.getByRole('link',{name:'Tambah DP'})).toHaveAttribute('href','/pembelian/penyelesaian/dp/pesanan/'+id(3)+'/baru/advance');
});
it('actions follow the state of the order',async()=>{
 await mount(goods,{'/payments?':none,['/receiving/orders/']:receiving('0','100')});await screen.findByText('Belum diterima');expect(links()).toEqual(['Bayar DP','Terima Barang']);cleanup();
 await mount(goods,{'/payments?':none,'/receipts?':page([receipt]),['/receiving/orders/']:receiving('100','0')});await screen.findByText('Selesai');expect(links()).toEqual(['Bayar DP','Buat Tagihan','PN-1']);
 expect(screen.getByRole('link',{name:'Buat Tagihan'})).toHaveAttribute('href','/pembelian/penyelesaian/baru/invoice/'+id(6));cleanup();
 await mount(goods,{'/payments?':{...payments,status:'dibatalkan'},['/receiving/orders/']:receiving('0','100')});await screen.findByText('Total pesanan');expect(screen.queryByRole('link',{name:/DP$|Barang$/})).toBeNull();
});
it('an asset invoice is paid, allocated and batched from its own document',async()=>{
 await mount({kind:'asset'},{'/payments?':{...payments,scope:'asset_purchase',kind:'pembelian'}});await screen.findByText('Nilai tagihan');
 expect(links()).toEqual(['Catat pembayaran','Tambah DP','Alokasikan DP','Bayar bersama tagihan lain','Terima sisa DP']);
});
it('an asset bill names its payment status next to the figures',async()=>{
 const bill={...payments,scope:'asset_purchase',kind:'pesanan',advance_remaining_minor:'0'};
 const status=async(values:object)=>{await mount({kind:'asset'},{'/payments?':{...bill,...values}});await screen.findByText('Total DP');const text=screen.queryByText(/Status pembayaran/)?.textContent;cleanup();return text;};
 expect(await status({payable_minor:'0'})).toBe('Status pembayaran: Lunas');
 expect(await status({})).toBe('Status pembayaran: Dibayar sebagian');
 expect(await status({paid_minor:'0',allocated_minor:'0'})).toBe('Status pembayaran: Belum dibayar');
 expect(await status({invoiced:false})).toBeUndefined();
});
it('a direct purchase allocates a supplier advance without an order',async()=>{
 await mount({kind:'direct'},{'/invoices?':page([invoice]),'/direct-goods-advances?':page([{remaining_minor:'500'}])});
 const link=await screen.findByRole('link',{name:'Alokasikan DP'});expect(link.getAttribute('href')).toContain('direct_goods_allocation?supplier='+id(4)+'&invoice='+id(3));
 expect([fact('Nilai tagihan'),fact('DP dialokasikan'),fact('Dibayar'),fact('Sisa utang')]).toEqual(['Rp60.000,00','Rp20.000,00','Rp10.000,00','Rp30.000,00']);
});
it('a direct bill links only the allocations that name it, and says what it cannot link',async()=>{
 const allocation=(n:number,bill:string)=>({summary:{document_id:id(n),number:'AL-'+n,detail_path:'/pembelian/penyelesaian/uangsupplier/dokumen/'+id(n)},input:{advance:{document_id:id(30)},invoice:{document_id:bill},date:'2026-12-20',amount_minor:'1500000',reference:'x'},sources:[{kind:'paid_advance',number:'UM-1',source_path:'/pembelian/penyelesaian/uangsupplier/dokumen/'+id(30),amount_minor:'1500000'}]});
 await mount({kind:'direct'},{'/invoices?':page([{...invoice,remaining_minor:'0'}]),'/documents?':page([{document_id:id(21),kind:'direct_goods_allocation',status:'active'},{document_id:id(22),kind:'direct_goods_allocation',status:'active'},{document_id:id(23),kind:'direct_goods_allocation',status:'deleted'},{document_id:id(24),kind:'batch_payment',status:'active'}]),['/documents/'+id(21)]:allocation(21,id(3)),['/documents/'+id(22)]:allocation(22,id(99))});
 expect(await screen.findByRole('link',{name:'AL-21'})).toHaveAttribute('href','/pembelian/penyelesaian/uangsupplier/dokumen/'+id(21)+'?from=%2Fpembelian%2Ftagihan%2F'+id(3)+'%23jejak-dp');
 expect(links()).toEqual(['UM-1','AL-21']);expect(screen.getByText(/Rp5\.000,00 dari DP/)).toBeVisible();expect(screen.getByText('Lunas.')).toBeVisible();
 expect(vi.mocked(fetch).mock.calls.map(v=>String(v[0])).filter(v=>v.includes('/documents?')&&v.includes('kind='))).toEqual([]);
});
