import {useState,type ReactNode} from 'react';
import {QueryClient,QueryClientProvider,useQuery} from '@tanstack/react-query';
import {BrowserRouter} from 'react-router-dom';
import {LoadingStatus} from '../components/LoadingStatus';
import {AdvanceTrail,type TrailRow} from '../components/AdvanceTrail';
import {inTurn} from '../components/inTurn';
import {PagedTransactions} from '../components/PagedTransactions';
import {accessChanged,date,request,rupiah,scope,type Session} from '../receiving/api';
import type {components} from '../api/purchase-documents.generated';
import type {components as AdvanceComponents} from '../api/advances.generated';
import type {components as ReceivingComponents} from '../api/generated';
import type {components as MoneyComponents} from '../api/supplier-money-generated';
import {ASSET_STATUSES} from '../purchase-documents/api';
import '../receiving/receiving.scss';

type Payments=components['schemas']['Payments'];
type Entry=AdvanceComponents['schemas']['MoneySummary'];
type EntryPage=AdvanceComponents['schemas']['MoneySummaryPage'];
type OrderInvoices=AdvanceComponents['schemas']['MoneyInvoicePage'];
type Order=ReceivingComponents['schemas']['Order'];
type Receipts=ReceivingComponents['schemas']['Receipts'];
type Invoice=MoneyComponents['schemas']['Invoice'];
type MoneyPage=MoneyComponents['schemas']['SupplierMoneySummaryPage'];
type MoneyDetail=MoneyComponents['schemas']['SupplierMoneyDetail'];
type Paid=MoneyComponents['schemas']['DirectGoodsPaidAdvance'];
/** The server page names one document; every figure comes from the APIs. */
export type Source={kind:'order'|'asset'|'direct';id:string;supplier:string;number:string;writable:boolean;/** Order only: its own value, and whether goods receipts are in use. */total?:string;receiving?:boolean};
const MONEY='/api/v1/purchasing/supplier-money',DOCUMENTS='/api/v1/purchasing/documents',ADVANCES='/api/v1/purchasing/advances',RECEIVING='/api/v1/purchasing/receiving';
const FORM='/pembelian/penyelesaian/uangsupplier/baru/';
const client=new QueryClient({defaultOptions:{queries:{retry:false,staleTime:0,gcTime:300000,refetchOnWindowFocus:true}}});
const get=<T,>(prefix:string,path:string,session:Session|null,signal?:AbortSignal)=>request<T>(path,session,signal,undefined,false,prefix);
const owed=(value:string)=>value!=='0';
const form=(kind:string,values:Record<string,string>)=>FORM+kind+'?'+new URLSearchParams(values);

function Facts({rows}:{rows:[string,string][]}){return <dl className="receiving-facts">{rows.map(([label,value])=><div key={label}><dt>{label}</dt><dd>{rupiah(value)}</dd></div>)}</dl>;}
function Action({href,children,main=false}:{href:string;children:ReactNode;main?:boolean}){return <a className={'btn btn-'+(main?'primary':'outline-secondary')} href={href}>{children}</a>;}
function Failure({error,retry}:{error:unknown;retry:()=>void}){return <div role="alert" className="receiving-error">{error instanceof Error?error.message:'Data belum dapat dimuat.'}<button type="button" className="btn btn-outline-secondary" onClick={retry}>Coba lagi</button></div>;}

/** The same reading of paid, allocated and owed as the asset bill list. */
const paymentStatus=(v:Payments)=>ASSET_STATUSES[!owed(v.payable_minor)?'lunas':owed(v.paid_minor)||owed(v.allocated_minor)?'sebagian':'belum_dibayar'];
/** Asset purchase: advances and payments are recorded on the document itself. */
function Purchase({session,source}:{session:Session;source:Source}){
 const query=useQuery({queryKey:['purchase-payments',...scope(session),source.id],queryFn:({signal})=>get<Payments>(DOCUMENTS,'/payments?'+new URLSearchParams({id:source.id}),session,signal)});
 if(accessChanged(query.error))return <p role="alert">Akses atau perusahaan berubah. Buka kembali halaman ini.</p>;
 if(!query.data)return query.error?<Failure error={query.error} retry={()=>void query.refetch()}/>:<LoadingStatus/>;
 const v=query.data,write=source.writable&&session.capabilities.write&&v.status==='disetujui'&&v.kind!=='penawaran';
 const root='/pembelian-aset/dokumen/'+v.id,held=owed(v.advance_remaining_minor),due=v.invoiced&&owed(v.payable_minor);
 return <section className="receiving-section"><h3>Uang muka dan pembayaran</h3>
  {v.invoiced&&<p className="receiving-note">Status pembayaran: <strong>{paymentStatus(v)}</strong></p>}
  <Facts rows={[...(v.invoiced?[['Nilai tagihan',v.gross_minor]] as [string,string][]:[]),['Total DP',v.advance_minor],['DP dialokasikan',v.allocated_minor],...(owed(v.refunded_minor)?[['DP dikembalikan',v.refunded_minor]] as [string,string][]:[]),['Sisa DP',v.advance_remaining_minor],...(v.invoiced?[['Dibayar',v.paid_minor],['Sisa utang',v.payable_minor]] as [string,string][]:[])]}/>
  {write&&<div className="receiving-actions">
   {due&&<Action main href={root+'/keuangan/bayar'}>Catat pembayaran</Action>}
   <Action main={!v.invoiced} href={root+'/keuangan/dp'}>{owed(v.advance_minor)?'Tambah DP':'Bayar DP'}</Action>
   {held&&due&&<Action href={root+'/keuangan/alokasi'}>Alokasikan DP</Action>}
   {due&&<Action href={form('batch_payment',{supplier:v.supplier.value,invoice:v.id,nomor:v.number,from:root})}>Bayar bersama tagihan lain</Action>}
   {held&&<Action href={form('advance_refund',{supplier:v.supplier.value,owner:v.id,from:root})}>Terima sisa DP</Action>}
  </div>}
 </section>;
}
const RECEIPT_STATUS:Record<Receipts['items'][number]['status'],string>={physical_only:'Belum dinilai',recognized:'Diakui',deleted:'Dihapus'};
/** One order at a glance: its value, what was paid ahead, what arrived and what was billed. */
function OrderOverview({session,source}:{session:Session;source:Source}){
 const [lost,setLost]=useState(false);
 const key=(part:string)=>['purchase-payments',...scope(session),source.id,part];
 const by='page=1&per_page=100&q=';
 const money=useQuery({queryKey:key('money'),queryFn:({signal})=>get<Payments>(DOCUMENTS,'/payments?'+new URLSearchParams({id:source.id}),session,signal)});
 const order=useQuery({queryKey:key('order'),enabled:!!source.receiving,queryFn:({signal})=>get<Order>(RECEIVING,'/orders/'+source.id,session,signal)});
 const receipts=useQuery({queryKey:key('receipts'),enabled:!!source.receiving,queryFn:({signal})=>get<Receipts>(RECEIVING,'/receipts?'+by+'&order_id='+source.id,session,signal)});
 const invoices=useQuery({queryKey:key('invoices'),queryFn:({signal})=>get<OrderInvoices>(ADVANCES,'/orders/'+source.id+'/invoices?'+by,session,signal)});
 const all=[money,invoices,...(source.receiving?[order,receipts]:[])];
 const error=all.find(q=>q.error)?.error;
 if(lost||accessChanged(error))return <p role="alert">Akses atau perusahaan berubah. Buka kembali halaman ini.</p>;
 if(error)return <Failure error={error} retry={()=>{for(const q of all)if(q.error)void q.refetch();}}/>;
 if(!money.data||!invoices.data||source.receiving&&(!order.data||!receipts.data))return <LoadingStatus/>;
 const v=money.data,items=order.data?.items??[],open=v.status==='disetujui',write=source.writable&&session.capabilities.write&&open;
 const advance='/pembelian/penyelesaian/dp/pesanan/'+v.id,from='/pembelian/dokumen/'+v.id;
 const held=owed(v.advance_remaining_minor),paid=owed(v.advance_minor),due=v.invoiced&&owed(v.payable_minor);
 const arrived=receipts.data?.items.filter(r=>r.status!=='deleted')??[],bills=invoices.data.items,recognized=arrived.filter(r=>r.status==='recognized');
 const done=items.length>0&&items.every(i=>Number(i.remaining)<=0),some=items.some(i=>Number(i.received)>0);
 const receive=write&&!!order.data?.summary.can_receive,bill=write&&recognized.length>bills.length;
 const next=receive&&!bill?'receive':bill?'bill':due&&held?'allocate':'advance';
 return <><section className="receiving-section order-overview"><h3>Ringkasan pesanan</h3>
  <dl className="receiving-facts">
   <div><dt>Total pesanan</dt><dd><strong>{rupiah(source.total??v.gross_minor)}</strong></dd></div>
   <div><dt>DP</dt><dd>{paid?<><strong>{rupiah(v.advance_minor)}</strong><small>Sisa {rupiah(v.advance_remaining_minor)}{owed(v.refunded_minor)?' · dikembalikan '+rupiah(v.refunded_minor):''}</small></>:'Belum ada'}</dd></div>
   {source.receiving&&<div><dt>Penerimaan barang</dt><dd><strong>{done?'Selesai':some?'Diterima sebagian':'Belum diterima'}</strong>{items.map(i=><small key={i.id}>{items.length>1?i.label+': ':''}{i.received.replace('.',',')} dari {i.ordered.replace('.',',')} {i.source_unit}</small>)}</dd></div>}
   <div><dt>Tagihan</dt><dd>{v.invoiced?<><strong>{rupiah(v.gross_minor)}</strong><small>{due?'Sisa utang '+rupiah(v.payable_minor):'Lunas'}</small></>:'Belum ada'}</dd></div>
  </dl>
  {write&&<div className="receiving-actions">
   {held&&due&&<Action main={next==='allocate'} href={advance+'/baru/allocation'}>Alokasikan DP</Action>}
   {held&&<Action href={form('advance_refund',{supplier:v.supplier.value,owner:v.id,from})}>Terima sisa DP</Action>}
   {(!v.invoiced||due)&&<Action main={next==='advance'} href={advance+'/baru/advance'}>{paid?'Tambah DP':'Bayar DP'}</Action>}
   {receive&&<Action main={next==='receive'} href={'/pembelian/penerimaan/new/'+v.id}>Terima Barang</Action>}
   {bill&&<Action main={next==='bill'} href={recognized.length===1?'/pembelian/penyelesaian/baru/invoice/'+recognized[0].id:'/pembelian/penyelesaian/sumber/invoice?'+new URLSearchParams({q:v.number})}>Buat Tagihan</Action>}
  </div>}
  {!!(arrived.length+bills.length)&&<ul className="receiving-history order-documents">
   {arrived.map(r=><li key={r.id}><a href={'/pembelian/penerimaan/'+r.id}>{r.number}</a><span>Penerimaan · {date(r.received_on)} · {RECEIPT_STATUS[r.status]}</span></li>)}
   {bills.map(r=><li key={r.document_id}><a href={'/pembelian/penyelesaian/dokumen/'+r.document_id}>{r.number}</a><span>Tagihan · {date(r.date)} · {rupiah(r.gross_minor)}{owed(r.remaining_minor)?' · sisa '+rupiah(r.remaining_minor):' · lunas'}</span></li>)}
  </ul>}
 </section>
 {paid&&<PagedTransactions<Entry> identity={[...scope(session),'order-advances',v.id]} title="Riwayat DP & alokasi" description="DP mengurangi utang setelah dialokasikan ke Tagihan." searchLabel="Cari nomor atau referensi" partyLabel="Referensi / nomor" unit="catatan" empty="Belum ada catatan DP." onAccessLost={()=>setLost(true)}
  load={(q,page,size,signal)=>get<EntryPage>(ADVANCES,'/orders/'+v.id+'/documents?'+new URLSearchParams({q,page:String(page),per_page:String(size)}),session,signal)}
  row={r=>({id:r.document_id,date:r.date,name:r.reference,number:r.number,amount:r.amount_minor,status:r.status==='deleted'?'Dihapus':r.kind==='advance'?'DP':'Alokasi',hint:r.kind==='advance'?'Sisa '+rupiah(r.remaining_minor):'Ke '+r.invoice_number,href:'/pembelian/penyelesaian/dp/dokumen/'+r.document_id})}/>}</>;
}
/** The list of allocations does not name its bill; each allocation's own detail
 * does. Read them newest first and stop once the allocated amount is explained. */
async function directTrail(session:Session,source:Source,allocated:string,signal?:AbortSignal):Promise<TrailRow[]>{
 const from='?'+new URLSearchParams({from:'/pembelian/tagihan/'+source.id+'#jejak-dp'}),rows:TrailRow[]=[];let left=BigInt(allocated);
 for(let page=1;page<=5&&left>0n;page++){
  // The list filters by its older kinds only, so allocations are picked out here.
  const list=await get<MoneyPage>(MONEY,'/documents?'+new URLSearchParams({supplier_id:source.supplier,q:'',page:String(page),per_page:'100'}),session,signal);
  const open=list.items.filter(v=>v.kind==='direct_goods_allocation'&&v.status==='active');
  for(let at=0;at<open.length&&left>0n;at+=2){
   const details=await inTurn(open.slice(at,at+2),v=>get<MoneyDetail>(MONEY,'/documents/'+v.document_id,session,signal));
   for(const d of details){
    if(!('invoice'in d.input)||d.input.invoice.document_id!==source.id)continue;
    const dp=d.sources.find(v=>'kind'in v&&v.kind==='paid_advance');
    rows.push({id:d.summary.document_id,date:d.input.date,amount:d.input.amount_minor,allocation:{number:d.summary.number,href:d.summary.detail_path+from},advance:dp?{number:dp.number,href:dp.source_path+from}:null});
    left-=BigInt(d.input.amount_minor);
   }
  }
  if(!list.pagination.more)break;
 }
 return rows;
}
/** Direct purchase: a supplier advance can settle it without an order. */
function Direct({session,source}:{session:Session;source:Source}){
 const by=new URLSearchParams({supplier_id:source.supplier,q:source.number,page:'1',per_page:'100'});
 const query=useQuery({queryKey:['purchase-payments',...scope(session),source.id],queryFn:async({signal})=>{
  const row=(await get<{items:Invoice[]}>(MONEY,'/invoices?'+by,session,signal)).items.find(v=>v.source.document_id===source.id);
  if(!row)throw new Error('Ringkasan pembayaran belum dapat dimuat. Coba lagi.');
  return row;
 }});
 const due=!!query.data&&owed(query.data.remaining_minor),write=source.writable&&session.capabilities.write&&due;
 const advances=useQuery({queryKey:['purchase-payments',...scope(session),'direct',source.supplier],enabled:write,queryFn:({signal})=>get<{items:Paid[]}>(MONEY,'/direct-goods-advances?'+new URLSearchParams({supplier_id:source.supplier,q:'',page:'1',per_page:'100'}),session,signal)});
 const allocated=query.data?.allocated_minor??'0';
 const trail=useQuery({queryKey:['purchase-payments',...scope(session),source.id,'trail',allocated],enabled:owed(allocated),queryFn:({signal})=>directTrail(session,source,allocated,signal)});
 if(accessChanged(query.error))return <p role="alert">Akses atau perusahaan berubah. Buka kembali halaman ini.</p>;
 if(!query.data)return query.error?<Failure error={query.error} retry={()=>void query.refetch()}/>:<LoadingStatus/>;
 const v=query.data,held=advances.data?.items.some(row=>owed(row.remaining_minor)),values={supplier:source.supplier,invoice:source.id,nomor:source.number,from:'/pembelian/tagihan/'+source.id};
 return <section className="receiving-section"><h3>Pembayaran</h3><Facts rows={[['Nilai tagihan',v.gross_minor],['DP dialokasikan',v.allocated_minor],['Dibayar',v.paid_minor],['Sisa utang',v.remaining_minor]]}/>
  {!due&&<p className="receiving-note"><strong>Lunas.</strong> Tidak ada sisa utang.</p>}
  {write&&<div className="receiving-actions"><Action main href={'/pembelian/tagihan/'+source.id+'/bayar'}>Catat pembayaran</Action>{held&&<Action href={form('direct_goods_allocation',values)}>Alokasikan DP</Action>}<Action href={form('batch_payment',values)}>Bayar bersama tagihan lain</Action></div>}
  {write&&advances.data&&!held&&<p className="receiving-note">Pemasok ini belum mempunyai sisa DP pembelian langsung.</p>}
  {owed(allocated)&&(trail.error?<Failure error={trail.error} retry={()=>void trail.refetch()}/>:<AdvanceTrail rows={trail.data} allocated={allocated}/>)}</section>;
}
export function PurchasePayments({source}:{source:Source}){
 const session=useQuery({queryKey:['purchase-payments-session'],queryFn:({signal})=>get<Session>(MONEY,'/bootstrap',null,signal)});
 if(!session.data)return session.error?<Failure error={session.error} retry={()=>void session.refetch()}/>:<LoadingStatus/>;
 return source.kind==='direct'?<Direct session={session.data} source={source}/>:source.kind==='order'?<OrderOverview session={session.data} source={source}/>:<Purchase session={session.data} source={source}/>;
}
export function PurchasePaymentsRoot({source}:{source:Source}){return <QueryClientProvider client={client}><BrowserRouter><div className="receiving-app"><PurchasePayments source={source}/></div></BrowserRouter></QueryClientProvider>;}
