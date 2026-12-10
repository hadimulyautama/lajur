import {RecoveryHold,missingRecovery} from '../components/RecoveryHold';
import {Fragment,useEffect,useLayoutEffect,useRef,useState} from 'react';
import {QueryClient,QueryClientProvider,useInfiniteQuery,useQuery} from '@tanstack/react-query';
import {createBrowserRouter,RouterProvider,Link,Route,Routes,useNavigate,useParams,useSearchParams,useLocation} from 'react-router-dom';
import {ApiError,request,scope,pending,pendingKey,forget,date,rupiah,returnPath,type Schema,type Session,type Pending,type InvalidPending} from './api';
import {ReceiptForm} from './ReceiptForm';
import {call as settlementRead,type Schema as SettlementSchema} from '../purchasing/api';
import './receiving.scss';
export const client=new QueryClient({defaultOptions:{queries:{retry:false,staleTime:0,gcTime:300000,refetchOnWindowFocus:true},mutations:{retry:false}}});
const labels={physical_only:'Tiba fisik — belum masuk stok buku',recognized:'Sudah dicatat sebagai persediaan',deleted:'Dihapus'};
function errorText(e:unknown){return e instanceof Error?e.message:'Data belum dapat dimuat.';}
function State({error,retry}:{error?:unknown;retry?:()=>void}){return error?<div className="receiving-error" role="alert">{errorText(error)}{retry&&<button type="button" className="btn btn-outline-secondary" onClick={retry}>Coba lagi</button>}</div>:<div className="receiving-skeleton" aria-label="Memuat data" role="status"><span/><span/><span/></div>;}
function Back({to,children='Kembali'}:{to?:string;children?:string}){const location=useLocation();return <Link to={to??returnPath(location.state?.returnTo)} className="btn btn-outline-secondary back-link"><span aria-hidden="true">←</span> {children}</Link>;}
export function Recovery({session,value,onResolved}:{session:Session;value:Pending|InvalidPending;onResolved:(ack:Schema['Applied'])=>void}){
 const [error,setError]=useState('');const [checking,setChecking]=useState(false);
 const check=async()=>{if(checking||'invalid'in value)return;setChecking(true);setError('');try{
  const ack=await request<Schema['Applied']>('/requests/'+value.request_id,session);
  if(ack.receipt_id!==value.receipt_id||ack.event_id!==value.event_id)throw new Error('Status tidak cocok. Jangan membuat ulang transaksi.');
  forget(session);onResolved(ack);
 }catch(e){setError(e instanceof ApiError&&e.status===404?'Belum ditemukan. Ini belum membuktikan Simpan gagal; jangan membuat penerimaan baru. Periksa lagi setelah proses selesai.':errorText(e));}finally{setChecking(false);}};
 if('invalid'in value)return <RecoveryHold value={value}/>;
 return <section className="receiving-error" role="alert"><h2>Periksa hasil Simpan</h2><p>Permintaan {value.request_id}. Meninggalkan halaman tidak membatalkan proses Simpan. Formulir dikunci agar tidak tercatat dua kali.</p><button type="button" className="btn btn-primary" disabled={checking} onClick={()=>void check()}>{checking?'Memeriksa…':'Periksa status'}</button>{error&&<p>{error}</p>}</section>;
}
function List({session,orders=false}:{session:Session;orders?:boolean}){
 const [params,setParams]=useSearchParams();const q=params.get('q')??'';const sizeRaw=Number(params.get('per_page')??20);const size=[10,20,50,100].includes(sizeRaw)?sizeRaw:20;
 const page=Math.max(1,Math.min(10000,Number(params.get('page')??1)||1));const [search,setSearch]=useState(q);useEffect(()=>{setSearch(q);},[q]);
 const [mobile,setMobile]=useState(()=>matchMedia('(max-width: 760px)').matches);
 useEffect(()=>{const media=matchMedia('(max-width: 760px)');const changed=()=>setMobile(media.matches);media.addEventListener('change',changed);return()=>media.removeEventListener('change',changed);},[]);
 const endpoint=orders?'/orders':'/receipts';const queryKey=['receiving',...scope(session),endpoint,q,size,mobile?'append':page];
 const get=(p:number,signal:AbortSignal)=>request<Schema['Orders']|Schema['Receipts']>(endpoint+'?'+new URLSearchParams({q,per_page:String(size),page:String(p)}),session,signal);
 const query=useInfiniteQuery({queryKey,initialPageParam:mobile?1:page,queryFn:({pageParam,signal})=>get(pageParam,signal),getNextPageParam:last=>last.pagination.more?last.pagination.page+1:undefined});
 type Row=Schema['OrderSummary']|Schema['ReceiptSummary'];const all:Row[]=[];for(const p of query.data?.pages??[])all.push(...p.items);const items=[...new Map(all.map(x=>[x.id,x])).values()];
 const last=query.data?.pages.at(-1)?.pagination;const sentinel=useRef<HTMLDivElement>(null);const list=useRef<HTMLUListElement>(null);
 const positionKey='receiving-list-scroll:'+scope(session).join(':')+endpoint+'?'+params.toString();
 const scrollTarget=()=>{let node=list.current?.parentElement;while(node){const style=getComputedStyle(node);if(/auto|scroll/.test(style.overflowY)&&node.scrollHeight>node.clientHeight)return node;node=node.parentElement;}return document.scrollingElement as HTMLElement|null;};
 const remember=()=>{try{sessionStorage.setItem(positionKey,String(scrollTarget()?.scrollTop??0));}catch{/* navigation still works */}};
 const restored=useRef(false);const restoreKey=useRef(positionKey);if(restoreKey.current!==positionKey){restoreKey.current=positionKey;restored.current=false;}
 useLayoutEffect(()=>{if(!items.length||restored.current)return;restored.current=true;let y=0;try{y=Number(sessionStorage.getItem(positionKey)??0);}catch{/* optional */}requestAnimationFrame(()=>scrollTarget()?.scrollTo({top:y,behavior:'instant'}));},[items.length,positionKey]);
 useEffect(()=>{if(!mobile||!sentinel.current||!('IntersectionObserver'in window))return;const obs=new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)&&query.hasNextPage&&!query.isFetching&&!query.isError)void query.fetchNextPage();},{rootMargin:'120px'});obs.observe(sentinel.current);return()=>obs.disconnect();},[mobile,query.hasNextPage,query.isFetching,query.isError]);
 const change=(next:Record<string,string>)=>{setParams({...Object.fromEntries(params),...next});restored.current=true;scrollTarget()?.scrollTo({top:0,behavior:'instant'});};
 return <><div className="receiving-heading"><div><h2>{orders?'Pilih Pemesanan':'Riwayat penerimaan'}</h2><p>{orders?'Pilih sumber penerimaan. Barang, satuan dan rasio mengikuti versi Pemesanan.':'Buka transaksi untuk melihat jumlah, nilai, status dan riwayatnya.'}</p></div>{orders?<Back/>:<Link to="/orders" className="btn btn-primary"><span aria-hidden="true">＋</span> Terima barang</Link>}</div>
  <form className="receiving-filter" onSubmit={e=>{e.preventDefault();change({q:search,page:'1'});}}><label>Cari nomor atau pemasok<input value={search} maxLength={160} onChange={e=>setSearch(e.target.value)}/></label><button type="submit" className="btn btn-outline-secondary">Cari</button></form>
  {!query.data?<State error={query.error} retry={()=>void query.refetch()}/>:<>
   {query.isError&&!query.isFetchNextPageError&&<State error={new Error('Pembaruan gagal. Daftar masih menampilkan hasil terakhir. '+errorText(query.error))} retry={()=>void query.refetch()}/>}
   {!items.length?<div className="receiving-empty">{orders?'Belum ada Pemesanan barang yang cocok.':'Belum ada penerimaan yang cocok.'}</div>:<ul ref={list} className="receiving-list">{items.map((row,index)=>{
    const receipt='received_on'in row?row:null;const day=receipt?receipt.received_on:(row as Schema['OrderSummary']).date;const previous=items[index-1];const priorDay=previous?('received_on'in previous?previous.received_on:previous.date):null;const month=day.slice(0,7);return <Fragment key={row.id}>{mobile&&month!==priorDay?.slice(0,7)&&<li className="receiving-month"><h3>{new Intl.DateTimeFormat('id-ID',{month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(day+'T00:00:00Z'))}</h3></li>}<li><Link to={orders?'/new/'+row.id:'/'+row.id} state={{returnTo:(orders?'/orders':'/')+'?'+params.toString()}} onClick={remember}><div><strong>{row.supplier.label}</strong><span className="receiving-number">{row.number}</span></div>
     <div><time>{date(receipt?receipt.received_on:(row as Schema['OrderSummary']).date)}</time>{receipt?<span className={'receiving-badge '+receipt.status}>{labels[receipt.status]}</span>:<span>{(row as Schema['OrderSummary']).hold_reason??'Siap diterima'}</span>}</div>
     {receipt&&<strong className="receiving-amount">{rupiah(receipt.total_minor)}</strong>}</Link></li></Fragment>;
   })}</ul>}
   {query.isFetchNextPageError&&<State error={query.error} retry={()=>void query.fetchNextPage()}/>}
   <div ref={sentinel} className="receiving-sentinel" aria-hidden="true"/>
   <div className="receiving-pagination"><label>Tampilkan<select aria-label="Jumlah per halaman" value={size} onChange={e=>change({per_page:e.target.value,page:'1'})}>{[10,20,50,100].map(n=><option key={n}>{n}</option>)}</select></label><span>{last?.total??0} transaksi</span>
    {mobile?<button className="btn btn-outline-secondary" type="button" disabled={!query.hasNextPage||query.isFetching} onClick={()=>void query.fetchNextPage()}>{query.isFetchingNextPage?'Memuat…':query.hasNextPage?'Muat berikutnya':'Semua sudah ditampilkan'}</button>:<><button type="button" className="btn btn-outline-secondary" disabled={page<=1||query.isFetching} onClick={()=>change({page:String(page-1)})}>Sebelumnya</button><span>Halaman {page}</span><button type="button" className="btn btn-outline-secondary" disabled={!last?.more||query.isFetching} onClick={()=>change({page:String(page+1)})}>Berikutnya</button></>}
   </div>
  </>}
 </>;
}
function Editor({session,onUncertain,onAccessLost}:{session:Session;onUncertain:()=>void;onAccessLost:()=>void}){
 const {id,orderId}=useParams();const location=useLocation();const [params]=useSearchParams();const requested=params.get('action');const action=id&&['update','recognize','delete'].includes(requested??'')?requested as 'update'|'recognize'|'delete':undefined;
 const receipt=useQuery({queryKey:['receiving',...scope(session),'receipt',id],queryFn:({signal})=>request<Schema['Receipt']>('/receipts/'+id,session,signal),enabled:!!id});
 const source=orderId??receipt.data?.summary.order_id;
 const order=useQuery({queryKey:['receiving',...scope(session),'order',source],queryFn:({signal})=>request<Schema['Order']>('/orders/'+source,session,signal),enabled:!!source});
 if(id&&!receipt.data)return <State error={receipt.error} retry={()=>void receipt.refetch()}/>;
 if(!order.data)return <State error={order.error} retry={()=>void order.refetch()}/>;
 if(!session.capabilities.write)return <div role="alert">Akses pencatatan tidak tersedia.<Back/></div>;
 if(id&&(!action||!receipt.data?.actions[action]))return <div role="alert">{receipt.data?.actions.hold_reason??'Tindakan tidak tersedia.'}<Back to={'/'+id}/></div>;
 if(!id&&!order.data.summary.can_receive)return <div role="alert">{order.data.summary.hold_reason}<Back to="/orders"/></div>;
 return <ReceiptForm key={[source,id,action,receipt.data?.summary.revision].join(':')} session={session} order={order.data} receipt={receipt.data} action={action} returnTo={returnPath(location.state?.returnTo,orderId?'/orders':'/')} onUncertain={onUncertain} onAccessLost={onAccessLost}/>;
}
function Detail({session}:{session:Session}){
 const{id}=useParams();const location=useLocation();
 const query=useQuery({queryKey:['receiving',...scope(session),'receipt',id],queryFn:({signal})=>request<Schema['Receipt']>('/receipts/'+id,session,signal)});
 const source=useQuery({queryKey:['receiving',...scope(session),'order',query.data?.summary.order_id],queryFn:({signal})=>request<Schema['Order']>('/orders/'+query.data!.summary.order_id,session,signal),enabled:!!query.data});
 const[historyPage,setHistoryPage]=useState(1);const[historySize,setHistorySize]=useState(20);
 const history=useQuery({queryKey:['receiving',...scope(session),'history',id,historyPage,historySize],queryFn:({signal})=>request<Schema['History']>('/receipts/'+id+'/history?'+new URLSearchParams({page:String(historyPage),per_page:String(historySize)}),session,signal),enabled:!!query.data});
 const settlementEnabled=document.getElementById('lajur-receiving')?.dataset.settlements==='1';
 const settlement=useQuery({queryKey:['purchasing',...scope(session),'source','invoice',id],queryFn:({signal})=>settlementRead<SettlementSchema['PurchaseSource']>('/sources/'+id+'?kind=invoice',session,signal),enabled:settlementEnabled&&query.data?.summary.status==='recognized'});
 if(!query.data)return <State error={query.error} retry={()=>void query.refetch()}/>;
 if(!source.data)return <State error={source.error} retry={()=>void source.refetch()}/>;
 const r=query.data,s=r.summary;return <>
  {(query.isError||source.isError)&&<State error={new Error('Pembaruan gagal. Rincian masih menampilkan hasil terakhir.')} retry={()=>{void query.refetch();void source.refetch();}}/>}
  <div className="receiving-heading"><div><span className="eyebrow">{s.number}</span><h2>{s.supplier.label}</h2><span className={'receiving-badge '+s.status}>{labels[s.status]}</span></div><Back/></div>
  <div className="receiving-section"><dl className="receiving-facts"><div><dt>Pemesanan</dt><dd><a href={'/pembelian/dokumen/'+s.order_id}>{s.order_number}</a></dd></div><div><dt>Gudang</dt><dd>{s.warehouse.label}</dd></div><div><dt>Tiba fisik</dt><dd>{date(s.received_on)}</dd></div><div><dt>Diakui sebagai persediaan</dt><dd>{s.control_on?date(s.control_on):'Belum diakui'}</dd></div><div><dt>Nilai</dt><dd>{rupiah(s.total_minor)}</dd></div><div><dt>Surat jalan / referensi</dt><dd>{r.input.delivery_number||'—'} / {r.input.reference||'—'}</dd></div></dl>
   <div className="receiving-items">{r.input.items.map(item=><div key={item.order_item_id}><strong>{source.data.items.find(x=>x.id===item.order_item_id)?.label??'Barang pada Pemesanan'}</strong><span>Jumlah tiba {item.quantity} {source.data.items.find(x=>x.id===item.order_item_id)?.source_unit}</span></div>)}</div>
   {s.status==='physical_only'&&<p>Jumlah di atas sudah tiba, tetapi belum menjadi stok buku atau jurnal. Catat ke persediaan pada penerimaan yang sama setelah kendali dan biaya terverifikasi.</p>}
   {session.capabilities.write&&<div className="receiving-actions">{r.actions.recognize&&<Link className="btn btn-primary" to={'/'+id+'/edit?action=recognize'} state={{returnTo:returnPath(location.state?.returnTo)}}>Catat ke persediaan</Link>}{r.actions.update&&<Link className="btn btn-outline-secondary" to={'/'+id+'/edit?action=update'} state={{returnTo:returnPath(location.state?.returnTo)}}>Ubah</Link>}{r.actions.delete&&<Link className="btn btn-outline-danger" to={'/'+id+'/edit?action=delete'} state={{returnTo:returnPath(location.state?.returnTo)}}>Hapus</Link>}</div>}
   {r.actions.hold_reason&&<p className="receiving-hold">{r.actions.hold_reason}</p>}
   {settlementEnabled&&s.status==='recognized'&&<section className="receiving-section"><h3>Penagihan penerimaan</h3>{!settlement.data?<State error={settlement.error} retry={()=>void settlement.refetch()}/>:<><p>Nilai yang belum ditagih {rupiah(settlement.data.available_minor)}. Membuat tagihan tidak menambah stok lagi.</p>{session.capabilities.write&&settlement.data.can_create?<a className="btn btn-primary" href={'/pembelian/penyelesaian/baru/invoice/'+id}>Buat tagihan</a>:<p>{settlement.data.hold_reason??'Pencatatan tidak tersedia untuk akses ini.'}</p>}</>}</section>}
  </div>
  <section className="receiving-section"><h3>Riwayat perubahan</h3>{history.data&&history.isError&&<State error={new Error("Pembaruan riwayat gagal. Riwayat masih menampilkan hasil terakhir.")} retry={()=>void history.refetch()}/>}{!history.data?<State error={history.error} retry={()=>void history.refetch()}/>:<><ol className="receiving-history">{history.data.items.map(h=><li key={h.event_id}><strong>Versi {h.revision} · {h.action}</strong><span>{h.actor_label} · {new Intl.DateTimeFormat('id-ID',{dateStyle:'short',timeStyle:'short',timeZone:'Asia/Jakarta'}).format(new Date(h.recorded_at))} WIB</span><p>{h.reason||'Penerimaan awal'}</p><div>{h.journal_ids.map(j=><a key={j} href={'/jurnal/'+j}>Buka jurnal</a>)}</div><small>{h.stock_document_ids.length} catatan mutasi stok tertaut</small></li>)}</ol><div className="receiving-pagination"><label>Tampilkan<select value={historySize} onChange={e=>{setHistorySize(Number(e.target.value));setHistoryPage(1);}}>{[10,20,50,100].map(n=><option key={n}>{n}</option>)}</select></label><span>{history.data.pagination.total} perubahan</span><button type="button" className="btn btn-outline-secondary" disabled={historyPage<=1} onClick={()=>setHistoryPage(p=>p-1)}>Sebelumnya</button><span>Halaman {historyPage}</span><button type="button" className="btn btn-outline-secondary" disabled={!history.data.pagination.more} onClick={()=>setHistoryPage(p=>p+1)}>Berikutnya</button></div></>}</section>
 </>;
}
function Workspace({session}:{session:Session}){
 const navigate=useNavigate();const location=useLocation();const previousPath=useRef(location.pathname);useEffect(()=>{if(previousPath.current!==location.pathname){previousPath.current=location.pathname;document.querySelector<HTMLElement>('#main-content')?.focus({preventScroll:true});}},[location.pathname]);const[pendingValue,setPendingValue]=useState<Pending|InvalidPending|null>(()=>pending(session));const[accessLost,setAccessLost]=useState(false);
 return <><header className="receiving-workspace-header"><h1>Pembelian</h1><nav className="receiving-breadcrumb" aria-label="Jejak halaman"><span>Pembelian</span><span aria-hidden="true"> / </span>{location.pathname==='/'?<span aria-current="page">Penerimaan</span>:<><Link to="/">Penerimaan</Link><span aria-hidden="true"> / </span><span>{location.pathname.startsWith('/new/')?'Terima barang':location.pathname==='/orders'?'Pilih Pemesanan':location.pathname.endsWith('/edit')?'Ubah penerimaan':'Detail penerimaan'}</span></>}</nav><nav aria-label="Tahapan Pembelian"><a href="/pembelian?tab=penawaran">Penawaran</a><a href="/pembelian?tab=pemesanan">Pemesanan</a><Link to="/" aria-current="page">Penerimaan</Link><a href="/pembelian/tagihan">Tagihan</a><a href="/pembelian/utang">Utang Pemasok</a></nav></header>
  {accessLost?<div role="alert" className="receiving-error">Akses atau perusahaan berubah. Pencatatan dihentikan. Buka kembali halaman pada perusahaan yang benar.<button type="button" className="btn btn-outline-secondary" onClick={()=>window.location.reload()}>Muat ulang</button></div>:pendingValue?<Recovery session={session} value={pendingValue} onResolved={ack=>{setPendingValue(null);void client.invalidateQueries({queryKey:['receiving',...scope(session)]});navigate('/'+ack.receipt_id,{replace:true});}}/>:<Routes>
   <Route path="/" element={<List session={session}/>}/><Route path="/orders" element={<List session={session} orders/>}/>
   <Route path="/new/:orderId" element={<Editor session={session} onUncertain={()=>setPendingValue(pending(session)??missingRecovery())} onAccessLost={()=>setAccessLost(true)}/>}/>
   <Route path="/:id/edit" element={<Editor session={session} onUncertain={()=>setPendingValue(pending(session)??missingRecovery())} onAccessLost={()=>setAccessLost(true)}/>}/>
   <Route path="/:id" element={<Detail session={session}/>}/><Route path="*" element={<div>Halaman tidak ditemukan.<Back/></div>}/>
  </Routes>}
 </>;
}
export function Application(){
 const bootstrap=useQuery({queryKey:['receiving-bootstrap'],queryFn:({signal})=>request<Session>('/bootstrap',null,signal)});
 const first=useRef<Session|null>(null);if(bootstrap.data&&!first.current)first.current=bootstrap.data;
 if(!first.current)return <div className="receiving-app"><header><h1>Penerimaan Barang</h1></header><State error={bootstrap.error} retry={()=>void bootstrap.refetch()}/></div>;
 const session=first.current;
 const changed=bootstrap.data&&(bootstrap.data.actor_id!==session.actor_id||bootstrap.data.company_id!==session.company_id);
 if(changed||bootstrap.error instanceof ApiError&&[401,403].includes(bootstrap.error.status))return <div className="receiving-app"><h1>Penerimaan Barang</h1><div role="alert">Sesi atau perusahaan berubah. Buka kembali halaman.<button type="button" onClick={()=>window.location.reload()}>Muat ulang</button></div></div>;
 return <div className="receiving-app"><Workspace key={pendingKey(session)} session={session}/></div>;
}
const router=createBrowserRouter([{path:"*",element:<Application/>}],{basename:"/pembelian/penerimaan"});
export function ReceivingRoot(){return <QueryClientProvider client={client}><RouterProvider router={router}/></QueryClientProvider>;}
