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
it('an order shows its advances and every advance action',async()=>{
 await mount({},{'/payments?':payments});
 expect(await screen.findByRole('link',{name:'Tambah DP'})).toHaveAttribute('href','/pembelian/penyelesaian/dp/pesanan/'+id(3)+'/baru/advance');
 expect([fact('Total DP'),fact('DP dialokasikan'),fact('Sisa DP'),fact('Sisa utang')]).toEqual(['Rp30.000,00','Rp20.000,00','Rp10.000,00','Rp30.000,00']);
 expect(links()).toEqual(expect.arrayContaining(['Alokasikan DP','Terima sisa DP']));expect(screen.queryByText('Catat pembayaran')).toBeNull();
});
it('an unpaid order starts with Bayar DP and a closed document offers nothing',async()=>{
 const none={...payments,advance_minor:'0',allocated_minor:'0',advance_remaining_minor:'0',invoiced:false,gross_minor:'0',paid_minor:'0',payable_minor:'0'};
 await mount({},{'/payments?':none});await screen.findByRole('link',{name:'Bayar DP'});expect(links()).toEqual(['Bayar DP']);cleanup();
 await mount({},{'/payments?':{...payments,status:'dibatalkan'}});await screen.findByText('Total DP');expect(screen.queryByRole('link',{name:/DP$/})).toBeNull();
});
it('an asset invoice is paid, allocated and batched from its own document',async()=>{
 await mount({kind:'asset'},{'/payments?':{...payments,scope:'asset_purchase',kind:'pembelian'}});await screen.findByText('Nilai tagihan');
 expect(links()).toEqual(['Catat pembayaran','Tambah DP','Alokasikan DP','Bayar bersama tagihan lain','Terima sisa DP']);
});
it('a direct purchase allocates a supplier advance without an order',async()=>{
 await mount({kind:'direct'},{'/invoices?':page([invoice]),'/direct-goods-advances?':page([{remaining_minor:'500'}])});
 const link=await screen.findByRole('link',{name:'Alokasikan DP'});expect(link.getAttribute('href')).toContain('direct_goods_allocation?supplier='+id(4)+'&invoice='+id(3));
 expect([fact('Nilai tagihan'),fact('DP dialokasikan'),fact('Dibayar'),fact('Sisa utang')]).toEqual(['Rp60.000,00','Rp20.000,00','Rp10.000,00','Rp30.000,00']);
});
