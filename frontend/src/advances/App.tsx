import {useEffect,useRef,useState} from 'react';
import {useInfiniteQuery,useQuery,useQueryClient} from '@tanstack/react-query';
import {Link,Route,Routes,useLocation,useNavigate,useParams,useSearchParams} from 'react-router-dom';
import {PagedTransactions,useAppendObserver,useMobileList,type TransactionRow} from '../components/PagedTransactions';
import {AdvanceForm} from './AdvanceForm';
import {accessChanged,call,date,forget,path,pending,rupiah,scope,type Kind,type Pending,type Schema,type Session} from './api';
export const moneyPrefix=(s:Session)=>['advances',...scope(s)];
const message=(e:unknown)=>e instanceof Error?e.message:'Data belum dapat dimuat.';
function State({error,retry}:{error?:unknown;retry?:()=>void}){return <section className="receiving-section"><p role={error?'alert':'status'}>{error?message(error):'Memuat data…'}</p>{!!error&&retry&&<button className="btn btn-outline-secondary" onClick={retry}>Coba lagi</button>}</section>;}
function Back({to}:{to:string}){return <Link className="btn btn-outline-secondary" to={to}>← Kembali</Link>;}
function OrderList({session,onAccessLost}:{session:Session;onAccessLost:()=>void}){
 const{orderId}=useParams();const[params,setParams]=useSearchParams();const filter=params.get('kind')??'';
 const order=useQuery({queryKey:[...moneyPrefix(session),'order',orderId],queryFn:({signal})=>call<Schema['MoneyOrder']>('/orders/'+orderId,session,signal)});
 useEffect(()=>{if(accessChanged(order.error))onAccessLost();},[order.error]);
 if(!order.data)return <State error={order.error} retry={()=>void order.refetch()}/>;
 const row=(r:Schema['MoneySummary']):TransactionRow=>({id:r.document_id,date:r.date,name:r.reference,number:r.number,amount:r.amount_minor,status:r.status==='deleted'?'Dihapus':r.kind==='advance'?'DP':'Alokasi',hint:r.kind==='advance'?'Sisa '+rupiah(r.remaining_minor):'Ke '+r.invoice_number,to:'/dp/dokumen/'+r.document_id});
 return <><div className="receiving-heading"><div><h2>DP & alokasi · {order.data.number}</h2><p>{order.data.supplier.label}</p></div><a className="btn btn-outline-secondary" href={order.data.detail_path}>← Kembali ke Pesanan</a></div>
 <section className="receiving-section"><dl className="receiving-facts"><div><dt>Sisa DP</dt><dd>{rupiah(order.data.advance_remaining_minor)}</dd></div><div><dt>Sisa utang Pesanan</dt><dd>{rupiah(order.data.payable_remaining_minor)}</dd></div></dl><label>Jenis catatan<select value={filter} onChange={e=>{const p=new URLSearchParams(params);if(e.target.value)p.set('kind',e.target.value);else p.delete('kind');p.delete('page');setParams(p);}}><option value="">Semua</option><option value="advance">DP</option><option value="allocation">Alokasi DP</option></select></label></section>
 <PagedTransactions<Schema['MoneySummary']> identity={[...scope(session),'advance-documents',orderId!,filter]} title="Riwayat DP & alokasi" description="DP belum mengurangi utang sampai dialokasikan ke Tagihan. Alokasi tidak mengubah kas atau stok." action={session.capabilities.write&&<div className="receiving-actions"><Link className="btn btn-primary" to={path(orderId!)+'/baru/advance'}>＋ Catat DP</Link><Link className="btn btn-outline-secondary" to={path(orderId!)+'/baru/allocation'}>Alokasikan DP</Link></div>} empty="Belum ada catatan DP atau alokasi pada Pesanan ini." row={row} onAccessLost={onAccessLost}
 load={(q,page,size,signal)=>call<Schema['MoneySummaryPage']>('/orders/'+orderId+'/documents?'+new URLSearchParams({q,page:String(page),per_page:String(size),...(filter?{kind:filter}:{})}),session,signal)}/></>;
}
function History({session,id,onAccessLost}:{session:Session;id:string;onAccessLost:()=>void}){
 const mobile=useMobileList();const[page,setPage]=useState(1),[size,setSize]=useState(20);
 const query=useInfiniteQuery({queryKey:[...moneyPrefix(session),'history',id,size,mobile?'append':page],initialPageParam:mobile?1:page,queryFn:({pageParam,signal})=>call<Schema['MoneyHistoryPage']>('/documents/'+id+'/history?'+new URLSearchParams({page:String(pageParam),per_page:String(size)}),session,signal),getNextPageParam:last=>last.pagination.more?last.pagination.page+1:undefined});
 useEffect(()=>{if(accessChanged(query.error))onAccessLost();},[query.error]);
 const entries=[...new Map((query.data?.pages.flatMap(p=>p.items)??[]).map(v=>[v.event_id,v])).values()];const last=query.data?.pages.at(-1)?.pagination;
 const sentinel=useAppendObserver(mobile,!!query.hasNextPage,query.isFetching,query.isError,()=>void query.fetchNextPage({cancelRefetch:false}));
 return <section className="receiving-section"><h3>Riwayat perubahan & jurnal</h3>{!query.data?<State error={query.error} retry={()=>void query.refetch()}/>:<><ol className="receiving-history">{entries.map(v=><li key={v.event_id}><strong>Versi {v.revision} · {{create:'Dibuat',update:'Diubah',delete:'Dihapus'}[v.action]}</strong><span>{v.actor_label} · {new Intl.DateTimeFormat('id-ID',{dateStyle:'short',timeStyle:'short',timeZone:'Asia/Jakarta'}).format(new Date(v.recorded_at))} WIB</span>{v.reason&&<p>{v.reason}</p>}<div>{v.journal_ids.map(id=><a key={id} href={'/jurnal/'+id}>Buka jurnal</a>)}</div></li>)}</ol><div ref={sentinel} aria-hidden="true"/>{query.isError&&<State error={query.error} retry={()=>void query.refetch()}/>}<div className="receiving-pagination"><label>Tampilkan<select aria-label="Jumlah riwayat perubahan" value={size} onChange={e=>{setSize(Number(e.target.value));setPage(1);}}>{[10,20,50,100].map(n=><option key={n}>{n}</option>)}</select></label><span>{last?.total??0} perubahan</span>{mobile?<button className="btn btn-outline-secondary" disabled={!query.hasNextPage||query.isFetching} onClick={()=>void query.fetchNextPage({cancelRefetch:false})}>{query.isFetching?'Memuat…':query.hasNextPage?'Muat berikutnya':'Semua ditampilkan'}</button>:<><button className="btn btn-outline-secondary" disabled={page<=1||query.isFetching} onClick={()=>setPage(v=>v-1)}>Sebelumnya</button><span>Halaman {page}</span><button className="btn btn-outline-secondary" disabled={!last?.more||query.isFetching} onClick={()=>setPage(v=>v+1)}>Berikutnya</button></>}</div></>}</section>;
}
function Detail({session,onAccessLost}:{session:Session;onAccessLost:()=>void}){
 const{id}=useParams();const query=useQuery({queryKey:[...moneyPrefix(session),'document',id],queryFn:({signal})=>call<Schema['MoneyDetail']>('/documents/'+id,session,signal)});
 useEffect(()=>{if(accessChanged(query.error))onAccessLost();},[query.error]);
 if(!query.data)return <State error={query.error} retry={()=>void query.refetch()}/>;
 const d=query.data,s=d.summary;
 return <>{query.isError&&<State error={query.error} retry={()=>void query.refetch()}/>}<div className="receiving-heading"><div><span className="eyebrow">{s.kind==='advance'?'DP Pembelian':'Alokasi DP'} · {s.number}</span><h2>{s.reference}</h2><span className="receiving-badge">{s.status==='deleted'?'Dihapus':'Aktif'}</span></div><Back to={path(s.order_id)}/></div>
 <section className="receiving-section"><dl className="receiving-facts"><div><dt>Tanggal</dt><dd>{date(s.date)}</dd></div><div><dt>Jumlah</dt><dd>{rupiah(s.amount_minor)}</dd></div><div><dt>Pesanan</dt><dd><a href={'/pembelian/dokumen/'+s.order_id}>{s.order_number}</a></dd></div>{s.kind==='advance'&&<div><dt>Sisa DP</dt><dd>{rupiah(s.remaining_minor)}</dd></div>}{s.invoice_id&&<div><dt>Tagihan tujuan</dt><dd><Link to={'/dokumen/'+s.invoice_id}>{s.invoice_number}</Link></dd></div>}</dl>
 <div className="receiving-actions">{session.capabilities.write&&(['update','delete']as const).map(action=>d.actions[action].allowed?<Link key={action} className={'btn btn-outline-'+(action==='delete'?'danger':'secondary')} to={'/dp/dokumen/'+id+'/'+(action==='delete'?'hapus':'ubah')}>{action==='delete'?'Hapus':'Ubah'}</Link>:<span key={action} className="receiving-hold">{action==='delete'?'Hapus':'Ubah'}: {d.actions[action].reason}</span>)}{session.capabilities.write&&s.kind==='advance'&&s.status==='active'&&s.remaining_minor!=='0'&&<Link className="btn btn-primary" to={path(s.order_id)+'/baru/allocation'}>Alokasikan DP</Link>}</div>
 </section><History session={session} id={id!} onAccessLost={onAccessLost}/></>;
}
function Editor({session,onAccessLost,onUncertain,onApplied}:{session:Session;onAccessLost:()=>void;onUncertain:()=>void;onApplied:(v:Schema['PurchaseApplied'])=>void}){
 const{orderId,kind:rawKind,id,mode}=useParams();const[params]=useSearchParams();
 const stored=useQuery({queryKey:[...moneyPrefix(session),'document',id],queryFn:({signal})=>call<Schema['MoneyDetail']>('/documents/'+id,session,signal),enabled:!!id});
 const order=useQuery({queryKey:[...moneyPrefix(session),'order',orderId??stored.data?.summary.order_id],queryFn:({signal})=>call<Schema['MoneyOrder']>('/orders/'+(orderId??stored.data!.summary.order_id),session,signal),enabled:!!(orderId??stored.data?.summary.order_id)});
 const invoiceId=!id&&rawKind==='allocation'?params.get('invoice'):null;
 const invoice=useQuery({queryKey:[...moneyPrefix(session),'invoice',invoiceId],queryFn:({signal})=>call<Schema['MoneyInvoice']>('/invoices/'+invoiceId,session,signal),enabled:!!invoiceId});
 const dpId=stored.data?.command.source.advance?.document_id;
 const dp=useQuery({queryKey:[...moneyPrefix(session),'document',dpId],queryFn:({signal})=>call<Schema['MoneyDetail']>('/documents/'+dpId,session,signal),enabled:!!dpId});
 const error=stored.error??order.error??invoice.error??dp.error;useEffect(()=>{if(accessChanged(error))onAccessLost();},[error]);
 if(id&&!stored.data||!order.data||invoiceId&&!invoice.data||dpId&&!dp.data)return <State error={error} retry={()=>{void stored.refetch();void order.refetch();if(invoiceId)void invoice.refetch();if(dpId)void dp.refetch();}}/>;
 const kind=stored.data?.summary.kind??rawKind as Kind;const action=id?(mode==='ubah'?'update':mode==='hapus'?'delete':undefined):undefined;
 if(!['advance','allocation'].includes(kind)||id&&!action)return <State error={new Error('Halaman tindakan tidak tersedia.')}/>;
 if(!session.capabilities.write)return <State error={new Error('Pencatatan sedang dinonaktifkan. Riwayat tetap tersedia.')}/>;
 if(action&&stored.data&&!stored.data.actions[action].allowed)return <section className="receiving-section"><h2>{action==='delete'?'Hapus':'Ubah'} belum tersedia</h2><p role="alert">{stored.data.actions[action].reason}</p><Back to={'/dp/dokumen/'+id}/></section>;
 return <AdvanceForm session={session} order={order.data} kind={kind} stored={stored.data} action={action} invoice={invoice.data} advanceLabel={dp.data?.summary.number} onAccessLost={onAccessLost} onUncertain={onUncertain} onApplied={onApplied}/>;
}
function Recovery({session,value,onResolved,onAccessLost}:{session:Session;value:Pending;onResolved:(v:Schema['PurchaseApplied'])=>void;onAccessLost:()=>void}){
 const result=useQuery({queryKey:[...moneyPrefix(session),'request',value.request_id],queryFn:({signal})=>call<Schema['PurchaseApplied']>('/requests/'+value.request_id,session,signal),retry:false});const published=useRef(false);
 useEffect(()=>{if(accessChanged(result.error))onAccessLost();if(result.data&&!published.current){published.current=true;onResolved(result.data);}},[result.data,result.error]);
 return <section className="receiving-section"><h2>Periksa hasil penyimpanan</h2><p role="status">{result.data?'Transaksi sudah tercatat. Membuka detail…':result.isFetching?'Memeriksa permintaan yang sama…':'Hasil belum dapat dipastikan. Jangan membuat transaksi pengganti atau mengulang Simpan.'}</p>{result.error&&<p role="alert">{message(result.error)}</p>}<button className="btn btn-primary" disabled={result.isFetching} onClick={()=>void result.refetch()}>Periksa lagi</button></section>;
}
function Workspace({session}:{session:Session}){
 const location=useLocation(),navigate=useNavigate(),cache=useQueryClient();const[lost,setLost]=useState(false),[uncertain,setUncertain]=useState(()=>pending(session));
 const access=()=>setLost(true);const applied=(ack:Schema['PurchaseApplied'])=>{forget(session);setUncertain(null);cache.removeQueries({queryKey:moneyPrefix(session)});cache.removeQueries({queryKey:['purchasing',...scope(session)]});cache.removeQueries({queryKey:['purchase-list',...scope(session)]});navigate('/dp/dokumen/'+ack.document_id,{replace:true});};
 if(lost)return <State error={new Error('Akses atau perusahaan berubah. Buka kembali halaman pada perusahaan yang benar.')}/>;
 if(uncertain)return <Recovery session={session} value={uncertain} onResolved={applied} onAccessLost={access}/>;
 return <Routes><Route path="pesanan/:orderId" element={<OrderList session={session} onAccessLost={access}/>}/><Route path="pesanan/:orderId/baru/:kind" element={<Editor key={location.pathname+location.search} session={session} onAccessLost={access} onUncertain={()=>setUncertain(pending(session))} onApplied={applied}/>}/><Route path="dokumen/:id/:mode" element={<Editor key={location.pathname} session={session} onAccessLost={access} onUncertain={()=>setUncertain(pending(session))} onApplied={applied}/>}/><Route path="dokumen/:id" element={<Detail session={session} onAccessLost={access}/>}/><Route path="*" element={<State error={new Error('Halaman DP tidak ditemukan.')}/>}/></Routes>;
}
export function AdvancesApplication({parent}:{parent:Session}){
 const bootstrap=useQuery({queryKey:['advances-bootstrap',...scope(parent)],queryFn:({signal})=>call<Session>('/bootstrap',parent,signal)});
 if(!bootstrap.data)return <State error={bootstrap.error} retry={()=>void bootstrap.refetch()}/>;
 const s=bootstrap.data;if(s.actor_id!==parent.actor_id||s.company_id!==parent.company_id||accessChanged(bootstrap.error))return <State error={new Error('Perusahaan atau akses berubah. Buka kembali halaman.')}/>;
 return <Workspace key={scope(s).join(':')} session={s}/>;
}
/** Receipt-backed invoice only. Legacy direct invoices cannot use this DP path. */
export function InvoiceAdvanceAction({session,id,active}:{session:Session;id:string;active:boolean}){
 const bootstrap=useQuery({queryKey:['advances-bootstrap',...scope(session)],queryFn:({signal})=>call<Session>('/bootstrap',session,signal),retry:false});
 const ready=!!bootstrap.data?.capabilities.write&&bootstrap.data.actor_id===session.actor_id&&bootstrap.data.company_id===session.company_id&&!bootstrap.error&&active;
 const source=useQuery({queryKey:[...moneyPrefix(session),'invoice',id],queryFn:({signal})=>call<Schema['MoneyInvoice']>('/invoices/'+id,session,signal),enabled:ready,retry:false});
 if(!ready||!source.data||source.error||source.data.remaining_minor==='0')return null;
 return <Link className="btn btn-outline-secondary" to={path(source.data.order_id)+'/baru/allocation?'+new URLSearchParams({invoice:id})}>Alokasikan DP</Link>;
}
