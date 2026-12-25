import {useRef,useState} from 'react';
import {QueryClient,QueryClientProvider,useQuery} from '@tanstack/react-query';
import {RouterProvider,useSearchParams} from 'react-router-dom';
import {LoadingStatus} from '../components/LoadingStatus';
import {PagedTransactions} from '../components/PagedTransactions';
import {accessChanged,scope,type Session} from '../receiving/api';
import {usePurchaseNavigation} from '../purchasing/usePurchaseNavigation';
import {usePurchaseShellGuard} from '../purchasing/usePurchaseShellGuard';
import {useWorkspaceRouter} from '../purchasing/workspace-router';
import {call,statusOf,STATUSES,type Schema} from './api';
import '../receiving/receiving.scss';

const client=new QueryClient({defaultOptions:{queries:{retry:false,staleTime:0,gcTime:300000,refetchOnWindowFocus:true}}});
const TABS={penawaran:{kind:'penawaran',title:'Penawaran'},pemesanan:{kind:'pesanan',title:'Pemesanan'}} as const;

function Changed(){return <div role="alert" className="receiving-error">Sesi atau perusahaan berubah. Muat ulang halaman untuk melanjutkan.<button type="button" className="btn btn-outline-secondary" onClick={()=>window.location.reload()}>Muat ulang</button></div>;}
function Documents({session}:{session:Session}){
 const[params,setParams]=useSearchParams();const[lost,setLost]=useState(false);
 const tab=params.get('tab')==='pemesanan'?'pemesanan':'penawaran';const{kind,title}=TABS[tab];const status=statusOf(params.get('status'));
 usePurchaseNavigation({family:'documents',pathname:'/'+tab,identity:session,back:'/pembelian',blocked:lost});
 if(lost)return <Changed/>;
 const choose=(value:string)=>{const next=new URLSearchParams(params);if(value==='semua')next.delete('status');else next.set('status',value);next.delete('page');setParams(next);};
 return <PagedTransactions<Schema['Document']> key={tab} identity={[...scope(session),'purchase-documents',kind,status]} titleRole="page" title={title+' Pembelian'} description="Belum mengubah stok, utang, kas atau jurnal." searchLabel="Cari nomor, pemasok atau barang"
  action={<a className="btn btn-primary" href={'/pembelian/baru?jenis='+kind}>Tambah {title}</a>}
  filters={<label>Status<select value={status} onChange={e=>choose(e.target.value)}><option value="semua">Semua status</option>{Object.entries(STATUSES).map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>}
  empty={'Belum ada '+title+' yang cocok.'} onAccessLost={()=>setLost(true)}
  load={(q,page,size,signal)=>call<Schema['DocumentPage']>('?'+new URLSearchParams({kind,q,status,page:String(page),per_page:String(size)}),session,signal)}
  row={r=>({id:r.id,date:r.date,name:r.supplier.label,number:r.number,amount:r.total_minor,status:STATUSES[r.status],hint:r.tax_undetermined?'Total sementara · PPN belum ditetapkan':undefined,href:'/pembelian/dokumen/'+r.id})}/>;
}
export function PurchaseDocumentsApplication(){
 const bootstrap=useQuery({queryKey:['purchase-documents-bootstrap'],queryFn:({signal})=>call<Session>('/bootstrap',null,signal)});
 const first=useRef<Session|null>(null);if(bootstrap.data&&!first.current)first.current=bootstrap.data;
 const session=first.current;
 const changed=accessChanged(bootstrap.error)||!!session&&!!bootstrap.data&&scope(bootstrap.data).join()!==scope(session).join();
 usePurchaseShellGuard(changed);
 return <div className="receiving-app">{changed?<Changed/>:session?<Documents session={session}/>:bootstrap.error?<div role="alert" className="receiving-error">{bootstrap.error.message}<button type="button" className="btn btn-outline-secondary" onClick={()=>void bootstrap.refetch()}>Coba lagi</button></div>:<LoadingStatus/>}</div>;
}
export function PurchaseDocumentsRoot(){const router=useWorkspaceRouter(<PurchaseDocumentsApplication/>,'/pembelian');return <QueryClientProvider client={client}><RouterProvider router={router}/></QueryClientProvider>;}
