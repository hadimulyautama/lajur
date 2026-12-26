import {PageTitle} from '../components/PageTitle';
import {useRef} from 'react';
import {createRoot} from 'react-dom/client';
import {QueryClient,QueryClientProvider,useQuery} from '@tanstack/react-query';
import {createBrowserRouter,RouterProvider} from 'react-router-dom';
import {SalesReturnsApplication} from './App';
import {call,type Session} from './api';
import {uuid} from '../components/exactRecovery';
import '../receiving/receiving.scss';
import './sales-returns.scss';
function validSession(v:unknown):v is Session{
 if(!v||typeof v!=='object')return false;const s=v as Session;
 return s.api_version==='1'&&uuid(s.actor_id)&&uuid(s.company_id)&&typeof s.company_name==='string'&&typeof s.csrf_token==='string'&&!!s.csrf_token&&typeof s.today==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(s.today)&&typeof s.capabilities?.read==='boolean'&&typeof s.capabilities.write==='boolean';
}
export function SalesReturnsBootstrap({companyHint,headingInShell=false}:{companyHint?:string;headingInShell?:boolean}){
 const captured=useRef(companyHint),changed=companyHint!==captured.current;
 const q=useQuery({queryKey:['sales-returns-bootstrap',captured.current],enabled:uuid(captured.current)&&!changed,retry:false,refetchOnWindowFocus:false,queryFn:async({signal})=>{
  const value=await call<unknown>('/bootstrap',null,signal);
  if(!validSession(value)||value.company_id!==captured.current)throw new Error('Akses atau perusahaan berubah. Buka kembali halaman pada perusahaan yang benar.');return value;
 }});
 const error=changed||!uuid(captured.current)?new Error('Perusahaan halaman berubah atau tidak sah. Buka kembali halaman.'):q.error;
 return <div className="receiving-app">{!headingInShell&&<PageTitle>Retur Penjualan</PageTitle>}{error?<section className="receiving-error" role="alert"><p>{error instanceof Error?error.message:'Akses belum dapat dimuat.'}</p>{!changed&&<button type="button" className="btn btn-outline-secondary" onClick={()=>void q.refetch()}>Coba lagi</button>}</section>:q.data?<SalesReturnsApplication session={q.data}/>:<p role="status">Memuat akses dan riwayat Retur…</p>}</div>;
}
const node=document.getElementById('lajur-sales-returns');
if(node){
 const companyHint=node.dataset.companyId;
 const client=new QueryClient({defaultOptions:{queries:{retry:false,staleTime:0,refetchOnWindowFocus:false},mutations:{retry:false}}});
 const router=createBrowserRouter([{path:'*',element:<SalesReturnsBootstrap companyHint={companyHint} headingInShell={node.dataset.headingInShell==='1'}/>}],{basename:'/penjualan/retur'});
 createRoot(node).render(<QueryClientProvider client={client}><RouterProvider router={router}/></QueryClientProvider>);
}
