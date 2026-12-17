import {LoadingStatus} from '../components/LoadingStatus';
import {useEffect,useRef,useState} from 'react';
import {useInfiniteQuery,useQuery,useQueryClient} from '@tanstack/react-query';
import {Link,Route,Routes,useLocation,useNavigate,useParams} from 'react-router-dom';
import {PagedTransactions,useMobileList,useAppendObserver} from '../components/PagedTransactions';
import {RecoveryHold} from '../components/RecoveryHold';
import {ReturnForm} from './ReturnForm';
import {SalesReturnRecovery} from './Recovery';
import {accessChanged,call,date,pending,rupiah,scope,type Pending,type InvalidPending,type Schema,type Session} from './api';
const key=(s:Session)=>['sales-returns',...scope(s)];
function State({error,retry}:{error?:unknown;retry?:()=>void}){if(!error)return <LoadingStatus/>;return <section className="receiving-section"><p role={error?'alert':'status'}>{error instanceof Error?error.message:'Data belum dapat dimuat.'}</p>{!!error&&retry&&<button type="button" className="btn btn-outline-secondary" onClick={retry}>Coba lagi</button>}</section>;}
function Lists({session,access,sources=false,catalogReturnTo='/'}:{session:Session;access:()=>void;sources?:boolean;catalogReturnTo?:string}){
 if(sources)return <PagedTransactions<Schema['SalesReturnSourceSummary']> identity={[...scope(session),'sales-return-sources']} title="Pilih Pengiriman" action={<Link className="btn btn-outline-secondary" to={catalogReturnTo}>← Kembali ke retur</Link>} description="Retur barang yang sudah dikirim dan belum seluruhnya ditagih. Satu retur memakai satu Pengiriman sumber." empty="Tidak ada Pengiriman yang cocok." searchLabel="Cari nomor atau pelanggan" partyLabel="Pelanggan / nomor" onAccessLost={access}
  load={(q,page,size,signal)=>call<Schema['SalesReturnSourcePage']>('/sources?'+new URLSearchParams({q,page:String(page),per_page:String(size)}),session,signal)}
  row={v=>({id:v.source.document_id,date:v.date,name:v.customer.label,number:v.number,amount:v.available_minor,status:v.can_create?'Dapat diretur':'Tertahan',hint:v.quantity_available+' '+v.unit+' tersedia',to:v.can_create?'/baru/'+v.source.document_id:undefined,disabledReason:v.hold_reason??undefined})}/>;
 return <PagedTransactions<Schema['SalesReturnSummary']> identity={[...scope(session),'sales-return-documents']} titleRole="page" title="Retur Penjualan" description="Retur dari pengiriman dan tagihan, dengan riwayat serta jurnal yang dapat ditelusuri." empty="Belum ada retur yang cocok." searchLabel="Cari nomor atau pelanggan" partyLabel="Pelanggan / nomor" onAccessLost={access} action={session.capabilities.write&&<Link className="btn btn-primary" to="/sumber">＋ Retur Pengiriman</Link>}
  load={(q,page,size,signal)=>call<Schema['SalesReturnDocumentPage']>('/documents?'+new URLSearchParams({q,page:String(page),per_page:String(size)}),session,signal)}
  row={v=>({id:v.document_id,date:v.date,name:v.customer.label,number:v.number,amount:v.total_minor,status:v.status==='deleted'?'Dihapus':'Aktif',hint:v.source_number,...(v.origin==='invoice'?{href:v.detail_path}:{to:'/dokumen/'+v.document_id})})}/>;
}
function History({session,id,access}:{session:Session;id:string;access:()=>void}){
 const mobile=useMobileList(),[page,setPage]=useState(1),[size,setSize]=useState(20);
 const q=useInfiniteQuery({queryKey:[...key(session),'history',id,size,mobile?'append':page],initialPageParam:mobile?1:page,queryFn:({pageParam,signal})=>call<Schema['SalesReturnHistoryPage']>('/documents/'+id+'/history?'+new URLSearchParams({page:String(pageParam),per_page:String(size)}),session,signal),getNextPageParam:p=>p.pagination.more?p.pagination.page+1:undefined,retry:false});
 useEffect(()=>{if(accessChanged(q.error))access();},[q.error]);
 const entries=[...new Map((q.data?.pages.flatMap(p=>p.items)??[]).map(v=>[v.event_id,v])).values()],last=q.data?.pages.at(-1)?.pagination;
 const sentinel=useAppendObserver(mobile,!!q.hasNextPage,q.isFetching,q.isError,()=>void q.fetchNextPage({cancelRefetch:false}));
 return <section className="receiving-section"><h3>Riwayat perubahan & jurnal</h3>{!q.data?<State error={q.error} retry={()=>void q.refetch()}/>:<><ol className="receiving-history">{entries.map(v=><li key={v.event_id}><strong>Versi {v.revision} · {{create:'Dibuat',update:'Diubah',delete:'Dihapus'}[v.action]}</strong><span>{v.actor.label} · {new Intl.DateTimeFormat('id-ID',{dateStyle:'short',timeStyle:'short',timeZone:'Asia/Jakarta'}).format(new Date(v.recorded_at))} WIB</span><p>{v.reason}</p><div>{v.journal.map(j=><a key={j.id} href={'/jurnal/'+j.id}>{j.number} · {j.kind}</a>)}</div></li>)}</ol><div ref={sentinel} aria-hidden="true"/>{q.isError&&<State error={q.error} retry={()=>void q.refetch()}/>}<div className="receiving-pagination"><label>Tampilkan<select aria-label="Jumlah riwayat perubahan" value={size} onChange={e=>{setSize(Number(e.target.value));setPage(1);}}>{[10,20,50,100].map(n=><option key={n}>{n}</option>)}</select></label>{mobile?q.hasNextPage&&<button disabled={q.isFetching} onClick={()=>void q.fetchNextPage({cancelRefetch:false})}>Muat berikutnya</button>:<><button disabled={page===1||q.isFetching} onClick={()=>setPage(p=>p-1)}>Sebelumnya</button><span>Halaman {page} · {last?.total??0} perubahan</span><button disabled={!last?.more||q.isFetching} onClick={()=>setPage(p=>p+1)}>Berikutnya</button></>}</div></>}</section>;
}
function Detail({session,access}:{session:Session;access:()=>void}){
 const{id}=useParams(),location=useLocation();const q=useQuery({queryKey:[...key(session),'document',id],queryFn:({signal})=>call<Schema['SalesReturnDetail']>('/documents/'+id,session,signal),retry:false});
 useEffect(()=>{if(accessChanged(q.error))access();},[q.error]);
 if(!q.data)return <State error={q.error} retry={()=>void q.refetch()}/>;
 const d=q.data,v=d.document,s=v.summary;
 // Return paths from server summaries must be closed by the read adapter. A
 // legacy invoice return keeps its existing detail and does not masquerade as SJ.
 return <><div className="receiving-heading"><div><h2>{s.number}</h2><p>{s.customer.label} · {s.status==='deleted'?'Dihapus':'Aktif'}</p></div><Link className="btn btn-outline-secondary" to={listReturn(location.state?.returnTo)}>← Kembali</Link></div>{s.status==='deleted'&&<p className="receiving-note">Retur sudah dihapus dan nilai aktifnya nol. Jumlah pada dokumen terakhir serta jurnal pembalik tetap dapat ditelusuri di riwayat.</p>}<section className="receiving-section"><dl className="receiving-facts"><div><dt>Tanggal</dt><dd>{date(v.input.returned_on)}</dd></div><div><dt>Pengiriman sumber</dt><dd>{s.source_number}</dd></div><div><dt>Barang</dt><dd>{d.source.item.label}</dd></div><div><dt>{s.status==='deleted'?'Jumlah pada dokumen terakhir':'Jumlah kembali'}</dt><dd>{v.input.items[0].quantity} {d.source.item.unit}</dd></div><div><dt>Gudang tujuan</dt><dd>{v.destination_warehouse.label}</dd></div><div><dt>Nilai retur aktif</dt><dd>{rupiah(s.total_minor)}</dd></div></dl><p>{v.reason}</p><div className="receiving-actions">{session.capabilities.write&&(['update','delete','duplicate']as const).map(a=>d.actions[a].allowed?<Link key={a} className={'btn btn-outline-'+(a==='delete'?'danger':'secondary')} to={'/dokumen/'+id+'/'+{update:'ubah',delete:'hapus',duplicate:'duplikat'}[a]} state={location.state}>{{update:'Ubah',delete:'Hapus',duplicate:'Duplikat'}[a]}</Link>:<span key={a} className="receiving-hold">{{update:'Ubah',delete:'Hapus',duplicate:'Duplikat'}[a]}: {d.actions[a].reason??'Tindakan belum tersedia.'}</span>)}</div></section><History session={session} id={id!} access={access}/></>;
}
function listReturn(raw:unknown,fallback='/'){if(typeof raw!=='string')return fallback;try{const u=new URL(raw,'https://return.invalid');if(u.origin==='https://return.invalid'&&['/','/sumber'].includes(u.pathname)&&[...u.searchParams.keys()].every(k=>['q','page','per_page'].includes(k)))return u.pathname+u.search;}catch{/* invalid context */}return fallback;}
function Editor({session,access,uncertain,applied}:{session:Session;access:()=>void;uncertain:(v:Pending)=>void;applied:(ack:Schema['SalesReturnApplied'])=>void}){
 const{id,sourceId,mode}=useParams(),navigate=useNavigate(),location=useLocation();
 const d=useQuery({queryKey:[...key(session),'document',id],queryFn:({signal})=>call<Schema['SalesReturnDetail']>('/documents/'+id,session,signal),enabled:!!id,retry:false});
 const sourceDocument=sourceId??d.data?.document.source.document_id;
 const s=useQuery({queryKey:[...key(session),'source',sourceDocument,mode==='duplikat'?null:id],queryFn:({signal})=>call<Schema['SalesReturnSource']>('/sources/'+sourceDocument+(id&&mode!=='duplikat'?'?excluding_document='+id:''),session,signal),enabled:!!sourceDocument,retry:false});
 useEffect(()=>{if(accessChanged(d.error)||accessChanged(s.error))access();},[d.error,s.error]);
 if(id&&!d.data)return <State error={d.error} retry={()=>void d.refetch()}/>;
 const action=mode==='ubah'?'update':mode==='hapus'?'delete':undefined;
 const guard=id?(mode==='duplikat'?d.data!.actions.duplicate:action?d.data!.actions[action]:undefined):undefined;
 const blocked=(message:string)=><><Link className="btn btn-outline-secondary" to={id?'/dokumen/'+id:listReturn(location.state?.returnTo,'/sumber')} state={location.state}>← {id?'Kembali ke detail':'Kembali ke sumber'}</Link><State error={new Error(message)}/></>;
 if(id&&(!guard||!guard.allowed))return blocked(guard?.reason??'Tindakan tidak tersedia.');
 if(!s.data)return <State error={s.error} retry={()=>void s.refetch()}/>;
 if(action&&d.data&&JSON.stringify(s.data.summary.source)!==JSON.stringify(d.data.document.source))return blocked('Pengiriman sumber telah dikoreksi. Riwayat retur tetap tersedia; tindakan ini belum dapat dilanjutkan.');
 return <ReturnForm session={session} source={s.data} stored={action?d.data?.document:undefined} preset={mode==='duplikat'?d.data?.document:undefined} action={action} onAccessLost={access} onUncertain={uncertain} onApplied={applied} onCancel={()=>navigate(id?'/dokumen/'+id:listReturn(location.state?.returnTo,'/sumber'),{state:location.state})}/>;
}
/** Parent supplies the authenticated company context. Scope change remounts the
 * workspace: no query, input or pending request migrates to a different tenant. */
export function SalesReturnsApplication({session}:{session:Session}){return <Workspace key={scope(session).join(':')} session={session}/>;}
function Workspace({session}:{session:Session}){
 const cache=useQueryClient(),navigate=useNavigate(),location=useLocation();const[lost,setLost]=useState(false),[held,setHeld]=useState<Pending|InvalidPending|null>(()=>pending(session));
 // Keep the document-list URL inside this tenant-scoped workspace. Direct
 // source links fall back to the catalogue, without relying on browser history.
 const catalogReturnTo=useRef('/');
 useEffect(()=>{if(location.pathname==='/')catalogReturnTo.current=listReturn(location.pathname+location.search);},[location.pathname,location.search]);
 const access=()=>setLost(true);
 const applied=(ack:Schema['SalesReturnApplied'])=>{setHeld(null);cache.removeQueries({queryKey:key(session)});navigate('/dokumen/'+ack.document_id,{replace:true,state:location.state});};
 if(lost)return <State error={new Error('Akses atau perusahaan berubah. Buka kembali halaman pada perusahaan yang benar.')}/>;
 if(held)return 'invalid'in held?<RecoveryHold value={held}/>:<SalesReturnRecovery session={session} value={held} resolved={applied}/>;
 const editor=<Editor key={location.pathname} session={session} access={access} uncertain={setHeld} applied={applied}/>;
 return <Routes><Route index element={<Lists session={session} access={access}/>}/><Route path="sumber" element={<Lists sources session={session} access={access} catalogReturnTo={catalogReturnTo.current}/>}/><Route path="baru/:sourceId" element={editor}/><Route path="dokumen/:id/:mode" element={editor}/><Route path="dokumen/:id" element={<Detail session={session} access={access}/>}/><Route path="*" element={<State error={new Error('Halaman Retur tidak ditemukan.')}/>}/></Routes>;
}
