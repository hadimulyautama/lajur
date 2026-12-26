import {useLayoutEffect,useRef,useState,type ReactElement} from 'react';
import {QueryClient,QueryClientProvider,useQuery} from '@tanstack/react-query';
import {RouterProvider,useSearchParams} from 'react-router-dom';
import {LoadingStatus} from '../components/LoadingStatus';
import {PagedTransactions} from '../components/PagedTransactions';
import {useListOrigin} from '../components/listOrigin';
import {accessChanged,scope,type Session} from '../receiving/api';
import {usePurchaseNavigation} from '../purchasing/usePurchaseNavigation';
import {usePurchaseShellGuard} from '../purchasing/usePurchaseShellGuard';
import {useWorkspaceRouter} from '../purchasing/workspace-router';
import {ASSET_STAGES,assetStageOf,assetStatusLabel,call,KIND_STATUSES,statusOf,STATUSES,type AssetStage,type AssetStatus,type Schema} from './api';
import '../receiving/receiving.scss';

const client=new QueryClient({defaultOptions:{queries:{retry:false,staleTime:0,gcTime:300000,refetchOnWindowFocus:true}}});
const TABS={penawaran:{kind:'penawaran',title:'Penawaran'},pemesanan:{kind:'pesanan',title:'Pemesanan'}} as const;

function Changed(){return <div role="alert" className="receiving-error">Sesi atau perusahaan berubah. Muat ulang halaman untuk melanjutkan.<button type="button" className="btn btn-outline-secondary" onClick={()=>window.location.reload()}>Muat ulang</button></div>;}
function Documents({session}:{session:Session}){
 const[params,setParams]=useSearchParams();const[lost,setLost]=useState(false);const list=useRef<HTMLDivElement>(null);useListOrigin(list);
 const tab=params.get('tab')==='pemesanan'?'pemesanan':'penawaran';const{kind,title}=TABS[tab];const status=statusOf(kind,params.get('status'));
 usePurchaseNavigation({family:'documents',pathname:'/'+tab,identity:session,back:'/pembelian',blocked:lost});
 if(lost)return <Changed/>;
 const choose=(value:string)=>{const next=new URLSearchParams(params);if(value==='semua')next.delete('status');else next.set('status',value);next.delete('page');setParams(next);};
 return <div ref={list}><PagedTransactions<Schema['Document']> key={tab} identity={[...scope(session),'purchase-documents',kind,status]} titleRole="page" title={title+' Pembelian'} description="Belum mengubah stok, utang, kas atau jurnal." searchLabel="Cari nomor, pemasok atau barang"
  action={<a className="btn btn-primary" href={'/pembelian/baru?jenis='+kind}>Tambah {title}</a>}
  filters={<label>Status<select value={status} onChange={e=>choose(e.target.value)}><option value="semua">Semua status</option>{KIND_STATUSES[kind].map(value=><option key={value} value={value}>{STATUSES[value]}</option>)}</select></label>}
  empty={'Belum ada '+title+' yang cocok.'} onAccessLost={()=>setLost(true)}
  load={(q,page,size,signal)=>call<Schema['DocumentPage']>('?'+new URLSearchParams({kind,q,status,page:String(page),per_page:String(size)}),session,signal)}
  row={r=>({id:r.id,date:r.date,name:r.supplier.label,number:r.number,amount:r.total_minor,status:STATUSES[r.status],hint:r.tax_undetermined?'Total sementara · PPN belum ditetapkan':undefined,href:'/pembelian/dokumen/'+r.id})}/></div>;
}
const START:Partial<Record<AssetStage,[string,string]>>={penawaran:['penawaran','Tambah Penawaran'],pemesanan:['pesanan','Tambah Pemesanan'],tagihan:['pembelian','Pembelian Langsung']};
const OLDER:Partial<Record<AssetStage,[string,string]>>={penawaran:['/penawaran-aset','Penawaran terdahulu'],tagihan:['/pembelian-aset/riwayat','Pembelian Aset terdahulu']};
/** Mirrors the server heading of this list, whichever tab it was opened from. */
function useAssetShell(stage:AssetStage){
 useLayoutEffect(()=>{
  const shell=document.querySelector<HTMLElement>('[data-purchase-shell]');if(!shell)return;
  const links=[...shell.querySelectorAll<HTMLAnchorElement>('[data-asset-stage]')];
  for(const link of links){if(link.dataset.assetStage===stage)link.setAttribute('aria-current','page');else link.removeAttribute('aria-current');}
  const context=shell.querySelector('[data-purchase-context]');if(context)context.textContent='Aset Tetap / '+ASSET_STAGES[stage].title;
  const crumbs=shell.querySelector('#page-breadcrumb');
  if(crumbs){
   const parent=document.createElement('li'),link=document.createElement('a'),leaf=document.createElement('li'),label=document.createElement('span');
   link.href='/pembelian';link.textContent='Pembelian';parent.append(link);label.setAttribute('aria-current','page');label.textContent='Aset Tetap';leaf.append(label);crumbs.replaceChildren(parent,leaf);
  }
  const back=shell.querySelector<HTMLElement>('#page-back');if(back)back.hidden=true;
  return()=>{for(const link of links)link.removeAttribute('aria-current');};
 },[stage]);
}
function AssetDocuments({session}:{session:Session}){
 const[params,setParams]=useSearchParams();const[lost,setLost]=useState(false);const list=useRef<HTMLDivElement>(null);useListOrigin(list);
 const stage=assetStageOf(params.get('tab'));const{title,statuses}=ASSET_STAGES[stage];
 const wanted=params.get('status') as AssetStatus;const status=statuses.includes(wanted)?wanted:'semua';
 useAssetShell(stage);usePurchaseShellGuard(lost);
 if(lost)return <Changed/>;
 const choose=(value:string)=>{const next=new URLSearchParams(params);if(value==='semua')next.delete('status');else next.set('status',value);next.delete('page');setParams(next);};
 const start=START[stage],older=OLDER[stage];
 return <div ref={list}><PagedTransactions<Schema['AssetDocument']> key={stage} identity={[...scope(session),'asset-documents',stage,status]} titleRole="page" title={title+' Aset Tetap'} description={stage==='penerimaan'?'Buka dokumen untuk mencatat atau memeriksa penerimaannya.':stage==='tagihan'?'Nilai tagihan tampil setelah tagihan diakui.':'Belum mengubah aset, utang, kas atau jurnal.'} searchLabel="Cari nomor, pemasok atau barang"
  action={start&&<a className="btn btn-primary" href={'/pembelian-aset/baru?jenis='+start[0]}>{start[1]}</a>}
  filters={<label>Status<select value={status} onChange={e=>choose(e.target.value)}><option value="semua">Semua status</option>{statuses.map(value=><option key={value} value={value}>{assetStatusLabel(stage,value)}</option>)}</select></label>}
  empty="Belum ada dokumen yang cocok." onAccessLost={()=>setLost(true)}
  load={(q,page,size,signal)=>call<Schema['AssetDocumentPage']>('/assets?'+new URLSearchParams({stage,q,status,page:String(page),per_page:String(size)}),session,signal)}
  row={r=>({id:r.id,date:r.date,name:r.supplier.label,number:r.number,amount:r.amount_minor,status:assetStatusLabel(stage,r.status),hint:stage==='penerimaan'||stage==='tagihan'?r.kind==='pembelian'?'Pembelian langsung':'Dari Pemesanan':undefined,href:'/pembelian-aset/dokumen/'+r.id+'?tab='+stage})}/>
  {older&&<details className="receiving-section"><summary>Riwayat dokumen sebelum pembaruan</summary><p>Dokumen lama tetap tercatat pada sumber asal; tidak disalin atau dihitung dua kali.</p><a className="btn btn-outline-secondary" href={older[0]}>{older[1]}</a></details>}</div>;
}
function Access({children}:{children:(session:Session)=>ReactElement}){
 const bootstrap=useQuery({queryKey:['purchase-documents-bootstrap'],queryFn:({signal})=>call<Session>('/bootstrap',null,signal)});
 const first=useRef<Session|null>(null);if(bootstrap.data&&!first.current)first.current=bootstrap.data;
 const session=first.current;
 const changed=accessChanged(bootstrap.error)||!!session&&!!bootstrap.data&&scope(bootstrap.data).join()!==scope(session).join();
 usePurchaseShellGuard(changed);
 return <div className="receiving-app">{changed?<Changed/>:session?children(session):bootstrap.error?<div role="alert" className="receiving-error">{bootstrap.error.message}<button type="button" className="btn btn-outline-secondary" onClick={()=>void bootstrap.refetch()}>Coba lagi</button></div>:<LoadingStatus/>}</div>;
}
function Root({base,children}:{base:string;children:(session:Session)=>ReactElement}){const router=useWorkspaceRouter(<Access>{children}</Access>,base);return <QueryClientProvider client={client}><RouterProvider router={router}/></QueryClientProvider>;}
export function PurchaseDocumentsRoot(){return <Root base="/pembelian">{session=><Documents session={session}/>}</Root>;}
export function AssetDocumentsRoot(){return <Root base="/pembelian-aset">{session=><AssetDocuments session={session}/>}</Root>;}
