import {useState,type ReactNode} from 'react';
import {QueryClient,QueryClientProvider,useQuery} from '@tanstack/react-query';
import {BrowserRouter} from 'react-router-dom';
import {LoadingStatus} from '../components/LoadingStatus';
import {PagedTransactions} from '../components/PagedTransactions';
import {accessChanged,request,rupiah,scope,type Session} from '../receiving/api';
import type {components} from '../api/purchase-documents.generated';
import type {components as AdvanceComponents} from '../api/advances.generated';
import type {components as MoneyComponents} from '../api/supplier-money-generated';
import '../receiving/receiving.scss';

type Payments=components['schemas']['Payments'];
type Entry=AdvanceComponents['schemas']['MoneySummary'];
type EntryPage=AdvanceComponents['schemas']['MoneySummaryPage'];
type Invoice=MoneyComponents['schemas']['Invoice'];
type Paid=MoneyComponents['schemas']['DirectGoodsPaidAdvance'];
/** The server page names one document; every figure comes from the APIs. */
export type Source={kind:'order'|'asset'|'direct';id:string;supplier:string;number:string;writable:boolean};
const MONEY='/api/v1/purchasing/supplier-money',DOCUMENTS='/api/v1/purchasing/documents',ADVANCES='/api/v1/purchasing/advances';
const FORM='/pembelian/penyelesaian/uangsupplier/baru/';
const client=new QueryClient({defaultOptions:{queries:{retry:false,staleTime:0,gcTime:300000,refetchOnWindowFocus:true}}});
const get=<T,>(prefix:string,path:string,session:Session|null,signal?:AbortSignal)=>request<T>(path,session,signal,undefined,false,prefix);
const owed=(value:string)=>value!=='0';
const form=(kind:string,values:Record<string,string>)=>FORM+kind+'?'+new URLSearchParams(values);

function Facts({rows}:{rows:[string,string][]}){return <dl className="receiving-facts">{rows.map(([label,value])=><div key={label}><dt>{label}</dt><dd>{rupiah(value)}</dd></div>)}</dl>;}
function Action({href,children,main=false}:{href:string;children:ReactNode;main?:boolean}){return <a className={'btn btn-'+(main?'primary':'outline-secondary')} href={href}>{children}</a>;}
function Failure({error,retry}:{error:unknown;retry:()=>void}){return <div role="alert" className="receiving-error">{error instanceof Error?error.message:'Data belum dapat dimuat.'}<button type="button" className="btn btn-outline-secondary" onClick={retry}>Coba lagi</button></div>;}

/** Goods order or asset purchase: advances are paid on the document itself. */
function Purchase({session,source}:{session:Session;source:Source}){
 const [lost,setLost]=useState(false);
 const query=useQuery({queryKey:['purchase-payments',...scope(session),source.id],queryFn:({signal})=>get<Payments>(DOCUMENTS,'/payments?'+new URLSearchParams({id:source.id}),session,signal)});
 if(lost||accessChanged(query.error))return <p role="alert">Akses atau perusahaan berubah. Buka kembali halaman ini.</p>;
 if(!query.data)return query.error?<Failure error={query.error} retry={()=>void query.refetch()}/>:<LoadingStatus/>;
 const v=query.data,order=v.scope==='goods_order',write=source.writable&&session.capabilities.write&&v.status==='disetujui'&&v.kind!=='penawaran';
 const root='/pembelian-aset/dokumen/'+v.id,advance='/pembelian/penyelesaian/dp/pesanan/'+v.id;
 const from=order?'/pembelian/dokumen/'+v.id:root,held=owed(v.advance_remaining_minor),due=v.invoiced&&owed(v.payable_minor),paid=owed(v.advance_minor);
 const refund=held&&<Action href={form('advance_refund',{supplier:v.supplier.value,owner:v.id,from})}>Terima sisa DP</Action>;
 return <><section className="receiving-section"><h3>{order?'Uang muka (DP)':'Uang muka dan pembayaran'}</h3>
  <Facts rows={[...(!order&&v.invoiced?[['Nilai tagihan',v.gross_minor]] as [string,string][]:[]),['Total DP',v.advance_minor],['DP dialokasikan',v.allocated_minor],...(owed(v.refunded_minor)?[['DP dikembalikan',v.refunded_minor]] as [string,string][]:[]),['Sisa DP',v.advance_remaining_minor],...(!order&&v.invoiced?[['Dibayar',v.paid_minor]] as [string,string][]:[]),...(v.invoiced?[['Sisa utang',v.payable_minor]] as [string,string][]:[])]}/>
  {write&&<div className="receiving-actions">
   {!order&&due&&<Action main href={root+'/keuangan/bayar'}>Catat pembayaran</Action>}
   <Action main={order||!v.invoiced} href={order?advance+'/baru/advance':root+'/keuangan/dp'}>{paid?'Tambah DP':'Bayar DP'}</Action>
   {held&&due&&<Action href={order?advance+'/baru/allocation':root+'/keuangan/alokasi'}>Alokasikan DP</Action>}
   {!order&&due&&<Action href={form('batch_payment',{supplier:v.supplier.value,invoice:v.id,nomor:v.number,from})}>Bayar bersama tagihan lain</Action>}
   {refund}
  </div>}
  {order&&v.invoiced&&<p className="receiving-note">Pembayaran lunas atau cicilan dicatat dari detail Tagihan.</p>}
 </section>
 {order&&paid&&<PagedTransactions<Entry> identity={[...scope(session),'order-advances',v.id]} title="Riwayat DP & alokasi" description="DP mengurangi utang setelah dialokasikan ke Tagihan." searchLabel="Cari nomor atau referensi" partyLabel="Referensi / nomor" unit="catatan" empty="Belum ada catatan DP." onAccessLost={()=>setLost(true)}
  load={(q,page,size,signal)=>get<EntryPage>(ADVANCES,'/orders/'+v.id+'/documents?'+new URLSearchParams({q,page:String(page),per_page:String(size)}),session,signal)}
  row={r=>({id:r.document_id,date:r.date,name:r.reference,number:r.number,amount:r.amount_minor,status:r.status==='deleted'?'Dihapus':r.kind==='advance'?'DP':'Alokasi',hint:r.kind==='advance'?'Sisa '+rupiah(r.remaining_minor):'Ke '+r.invoice_number,href:'/pembelian/penyelesaian/dp/dokumen/'+r.document_id})}/>}</>;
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
 if(accessChanged(query.error))return <p role="alert">Akses atau perusahaan berubah. Buka kembali halaman ini.</p>;
 if(!query.data)return query.error?<Failure error={query.error} retry={()=>void query.refetch()}/>:<LoadingStatus/>;
 const v=query.data,held=advances.data?.items.some(row=>owed(row.remaining_minor)),values={supplier:source.supplier,invoice:source.id,nomor:source.number,from:'/pembelian/tagihan/'+source.id};
 return <section className="receiving-section"><h3>Pembayaran</h3><Facts rows={[['Nilai tagihan',v.gross_minor],['DP dialokasikan',v.allocated_minor],['Dibayar',v.paid_minor],['Sisa utang',v.remaining_minor]]}/>
  {write&&<div className="receiving-actions"><Action main href={'/pembelian/tagihan/'+source.id+'/bayar'}>Catat pembayaran</Action>{held&&<Action href={form('direct_goods_allocation',values)}>Alokasikan DP</Action>}<Action href={form('batch_payment',values)}>Bayar bersama tagihan lain</Action></div>}
  {write&&advances.data&&!held&&<p className="receiving-note">Pemasok ini belum mempunyai sisa DP pembelian langsung.</p>}</section>;
}
export function PurchasePayments({source}:{source:Source}){
 const session=useQuery({queryKey:['purchase-payments-session'],queryFn:({signal})=>get<Session>(MONEY,'/bootstrap',null,signal)});
 if(!session.data)return session.error?<Failure error={session.error} retry={()=>void session.refetch()}/>:<LoadingStatus/>;
 return source.kind==='direct'?<Direct session={session.data} source={source}/>:<Purchase session={session.data} source={source}/>;
}
export function PurchasePaymentsRoot({source}:{source:Source}){return <QueryClientProvider client={client}><BrowserRouter><div className="receiving-app"><PurchasePayments source={source}/></div></BrowserRouter></QueryClientProvider>;}
