import {waktu} from '../components/waktu';
import {usePurchaseShellGuard} from '../purchasing/usePurchaseShellGuard';
import {LoadingStatus} from '../components/LoadingStatus';
import {useEffect,useLayoutEffect,useRef,useState,type ReactNode} from 'react';
import {useInfiniteQuery,useQuery,useQueryClient} from '@tanstack/react-query';
import {Link,Route,Routes,useLocation,useNavigate,useParams,useSearchParams} from 'react-router-dom';
import {AdvanceTrail,type TrailRow} from '../components/AdvanceTrail';
import {inTurn} from '../components/inTurn';
import {PagedTransactions,useAppendObserver,useMobileList,type TransactionRow} from '../components/PagedTransactions';
import {originHref,withOrigin} from '../supplier-money/navigation';
import {AdvanceForm} from './AdvanceForm';
import {accessChanged,call,date,forget,path,pending,rupiah,scope,type Kind,type Pending,type InvalidPending,type Schema,type Session} from './api';
export const moneyPrefix=(s:Session)=>['advances',...scope(s)];
const message=(e:unknown)=>e instanceof Error?e.message:'Data belum dapat dimuat.';
function State({error,retry}:{error?:unknown;retry?:()=>void}){if(!error)return <LoadingStatus/>;return <section className="receiving-section"><p role={error?'alert':'status'}>{message(error)}</p>{!!error&&retry&&<button className="btn btn-outline-secondary" onClick={retry}>Coba lagi</button>}</section>;}
function Back({to}:{to:string}){return <Link className="btn btn-outline-secondary back-link" to={to}>← Kembali</Link>;}
function OrderList({session,onAccessLost}:{session:Session;onAccessLost:()=>void}){
 const{orderId}=useParams();const[params,setParams]=useSearchParams();const filter=params.get('kind')??'';
 const order=useQuery({queryKey:[...moneyPrefix(session),'order',orderId],queryFn:({signal})=>call<Schema['MoneyOrder']>('/orders/'+orderId,session,signal)});
 useEffect(()=>{if(accessChanged(order.error))onAccessLost();},[order.error]);
 if(!order.data)return <State error={order.error} retry={()=>void order.refetch()}/>;
 const row=(r:Schema['MoneySummary']):TransactionRow=>({id:r.document_id,date:r.date,name:r.reference,number:r.number,amount:r.amount_minor,status:r.status==='deleted'?'Dihapus':r.kind==='advance'?'DP':'Alokasi',hint:r.kind==='advance'?'Sisa '+rupiah(r.remaining_minor):'Ke '+r.invoice_number,to:'/dp/dokumen/'+r.document_id});
 return <><div className="receiving-heading"><div><h2>DP & alokasi · {order.data.number}</h2><p>{order.data.supplier.label}</p></div></div>
 <section className="receiving-section"><dl className="receiving-facts"><div><dt>Sisa DP</dt><dd>{rupiah(order.data.advance_remaining_minor)}</dd></div><div><dt>Sisa utang Pesanan</dt><dd>{rupiah(order.data.payable_remaining_minor)}</dd></div></dl></section>
 <PagedTransactions<Schema['MoneySummary']> identity={[...scope(session),'advance-documents',orderId!,filter]} filters={<label>Jenis catatan<select value={filter} onChange={e=>{const p=new URLSearchParams(params);if(e.target.value)p.set('kind',e.target.value);else p.delete('kind');p.delete('page');setParams(p);}}><option value="">Semua</option><option value="advance">DP</option><option value="allocation">Alokasi DP</option></select></label>} title="Riwayat DP & alokasi" description="DP belum mengurangi utang sampai dialokasikan ke Tagihan. Alokasi tidak mengubah kas atau stok." action={session.capabilities.write&&<div className="receiving-actions"><Link className="btn btn-primary" to={path(orderId!)+'/baru/advance'}>＋ Catat DP</Link><Link className="btn btn-outline-secondary" to={path(orderId!)+'/baru/allocation'}>Alokasikan DP</Link></div>} empty="Belum ada catatan DP atau alokasi pada Pesanan ini." row={row} onAccessLost={onAccessLost}
 load={(q,page,size,signal)=>call<Schema['MoneySummaryPage']>('/orders/'+orderId+'/documents?'+new URLSearchParams({q,page:String(page),per_page:String(size),...(filter?{kind:filter}:{})}),session,signal)}/></>;
}
function History({session,id,onAccessLost}:{session:Session;id:string;onAccessLost:()=>void}){
 const mobile=useMobileList();const[page,setPage]=useState(1),[size,setSize]=useState(20);
 const query=useInfiniteQuery({queryKey:[...moneyPrefix(session),'history',id,size,mobile?'append':page],initialPageParam:mobile?1:page,queryFn:({pageParam,signal})=>call<Schema['MoneyHistoryPage']>('/documents/'+id+'/history?'+new URLSearchParams({page:String(pageParam),per_page:String(size)}),session,signal),getNextPageParam:last=>last.pagination.more?last.pagination.page+1:undefined});
 useEffect(()=>{if(accessChanged(query.error))onAccessLost();},[query.error]);
 const entries=[...new Map((query.data?.pages.flatMap(p=>p.items)??[]).map(v=>[v.event_id,v])).values()];const last=query.data?.pages.at(-1)?.pagination;
 const sentinel=useAppendObserver(mobile,!!query.hasNextPage,query.isFetching,query.isError,()=>void query.fetchNextPage({cancelRefetch:false}));
 return <section className="receiving-section"><h3>Riwayat perubahan & jurnal</h3>{!query.data?<State error={query.error} retry={()=>void query.refetch()}/>:<><ol className="receiving-history">{entries.map(v=><li key={v.event_id}><strong>Versi {v.revision} · {{create:'Dibuat',update:'Diubah',delete:'Dihapus'}[v.action]}</strong><span>{v.actor_label} · {waktu(v.recorded_at)}</span>{v.reason&&<p>{v.reason}</p>}<div>{v.journal_ids.map(id=><a key={id} href={'/jurnal/'+id}>Buka jurnal</a>)}</div></li>)}</ol><div ref={sentinel} aria-hidden="true"/>{query.isError&&<State error={query.error} retry={()=>void query.refetch()}/>}<div className="receiving-pagination"><label>Tampilkan<select aria-label="Jumlah riwayat perubahan" value={size} onChange={e=>{setSize(Number(e.target.value));setPage(1);}}>{[10,20,50,100].map(n=><option key={n}>{n}</option>)}</select></label><span>{last?.total??0} perubahan</span>{mobile?<button className="btn btn-outline-secondary" disabled={!query.hasNextPage||query.isFetching} onClick={()=>void query.fetchNextPage({cancelRefetch:false})}>{query.isFetching?'Memuat…':query.hasNextPage?'Muat berikutnya':'Semua ditampilkan'}</button>:<><button className="btn btn-outline-secondary" disabled={page<=1||query.isFetching} onClick={()=>setPage(v=>v-1)}>Sebelumnya</button><span>Halaman {page}</span><button className="btn btn-outline-secondary" disabled={!last?.more||query.isFetching} onClick={()=>setPage(v=>v+1)}>Berikutnya</button></>}</div></>}</section>;
}
function DetailAccounts({session,document,from}:{session:Session;document:Schema['MoneyDetail'];from:string|null}){
 const input=document.command.input;const dpId=document.command.source.advance?.document_id;const dp=useQuery({queryKey:[...moneyPrefix(session),'document',dpId],queryFn:({signal})=>call<Schema['MoneyDetail']>('/documents/'+dpId,session,signal),enabled:!!dpId});
 return <dl className="receiving-facts">{input&&'cash_account'in input&&<><div><dt>Rekening pembayaran</dt><dd>{input.cash_account}</dd></div><div><dt>Akun uang muka pemasok</dt><dd>{input.advance_account}</dd></div></>}{dpId&&<div><dt>DP sumber</dt><dd><Link to={withOrigin('/dp/dokumen/'+dpId,from)}>{dp.data?.summary.number??'Buka DP sumber'}</Link></dd></div>}</dl>;
}
function RefundAction({session,orderId,id}:{session:Session;orderId:string;id:string}){
 const order=useQuery({queryKey:[...moneyPrefix(session),'order',orderId],queryFn:({signal})=>call<Schema['MoneyOrder']>('/orders/'+orderId,session,signal)});
 if(!order.data||!document.querySelector('[data-supplier-money]'))return null;
 return <Link className="btn btn-outline-secondary" to={'/uangsupplier/baru/advance_refund?'+new URLSearchParams({supplier:order.data.supplier.value,owner:orderId,dp:id,from:'/pembelian/penyelesaian/dp/dokumen/'+id})}>Terima sisa DP</Link>;
}
/** The shell's Kembali: the page this was opened from, else the order the document names. */
function DetailParent({href}:{href:string}){useLayoutEffect(()=>{document.getElementById('page-back')?.setAttribute('href',href);},[href]);return null;}
function Detail({session,onAccessLost}:{session:Session;onAccessLost:()=>void}){
 const{id}=useParams(),[params]=useSearchParams(),from=params.get('from');const query=useQuery({queryKey:[...moneyPrefix(session),'document',id],queryFn:({signal})=>call<Schema['MoneyDetail']>('/documents/'+id,session,signal)});
 useEffect(()=>{if(accessChanged(query.error))onAccessLost();},[query.error]);
 if(!query.data)return <State error={query.error} retry={()=>void query.refetch()}/>;
 const d=query.data,s=d.summary;
 return <><DetailParent href={originHref(from)??'/pembelian/dokumen/'+s.order_id}/>{query.isError&&<State error={query.error} retry={()=>void query.refetch()}/>}<div className="receiving-heading"><div><span className="eyebrow">{s.kind==='advance'?'DP Pembelian':'Alokasi DP'} · {s.number}</span><h2>{s.reference}</h2><span className="receiving-badge">{s.status==='deleted'?'Dihapus':'Aktif'}</span></div></div>
 <section className="receiving-section"><dl className="receiving-facts"><div><dt>Tanggal</dt><dd>{date(s.date)}</dd></div><div><dt>Jumlah</dt><dd>{rupiah(s.amount_minor)}</dd></div><div><dt>Pesanan</dt><dd><a href={'/pembelian/dokumen/'+s.order_id}>{s.order_number}</a></dd></div>{s.kind==='advance'&&<div><dt>Sisa DP</dt><dd>{rupiah(s.remaining_minor)}</dd></div>}{s.invoice_id&&<div><dt>Tagihan tujuan</dt><dd><Link to={'/dokumen/'+s.invoice_id}>{s.invoice_number}</Link></dd></div>}</dl><DetailAccounts session={session} document={d} from={from}/>
 <div className="receiving-actions">{session.capabilities.write&&(['update','delete']as const).map(action=>d.actions[action].allowed?<Link key={action} className={'btn btn-outline-'+(action==='delete'?'danger':'secondary')} to={withOrigin('/dp/dokumen/'+id+'/'+(action==='delete'?'hapus':'ubah'),from)}>{action==='delete'?'Hapus':'Ubah'}</Link>:<span key={action} className="receiving-hold">{action==='delete'?'Hapus':'Ubah'}: {d.actions[action].reason}</span>)}{session.capabilities.write&&s.kind==='advance'&&s.status==='active'&&s.remaining_minor!=='0'&&<Link className="btn btn-primary" to={path(s.order_id)+'/baru/allocation?'+new URLSearchParams({advance:s.document_id})}>Alokasikan DP</Link>}{session.capabilities.write&&s.kind==='advance'&&s.status==='active'&&s.remaining_minor!=='0'&&<RefundAction session={session} orderId={s.order_id} id={id!}/>}</div>
 </section><History session={session} id={id!} onAccessLost={onAccessLost}/></>;
}
function Editor({session,onAccessLost,onUncertain,onApplied,draft,onDraftConsumed}:{session:Session;onAccessLost:()=>void;onUncertain:(v:Pending)=>void;onApplied:(v:Schema['PurchaseApplied'])=>void;draft?:Pending;onDraftConsumed:()=>void}){
 const{orderId,kind:rawKind,id,mode}=useParams();const[params]=useSearchParams();
 const stored=useQuery({queryKey:[...moneyPrefix(session),'document',id],queryFn:({signal})=>call<Schema['MoneyDetail']>('/documents/'+id,session,signal),enabled:!!id});
 const order=useQuery({queryKey:[...moneyPrefix(session),'order',orderId??stored.data?.summary.order_id],queryFn:({signal})=>call<Schema['MoneyOrder']>('/orders/'+(orderId??stored.data!.summary.order_id),session,signal),enabled:!!(orderId??stored.data?.summary.order_id)});
 const invoiceId=!id&&rawKind==='allocation'?params.get('invoice'):null;
 const invoice=useQuery({queryKey:[...moneyPrefix(session),'invoice',invoiceId],queryFn:({signal})=>call<Schema['MoneyInvoice']>('/invoices/'+invoiceId,session,signal),enabled:!!invoiceId});
 const dpId=stored.data?.command.source.advance?.document_id??(!id&&rawKind==='allocation'?params.get('advance'):null);
 const dp=useQuery({queryKey:[...moneyPrefix(session),'document',dpId],queryFn:({signal})=>call<Schema['MoneyDetail']>('/documents/'+dpId,session,signal),enabled:!!dpId});
 const error=stored.error??order.error??invoice.error??dp.error;useEffect(()=>{if(accessChanged(error))onAccessLost();},[error]);
 if(id&&!stored.data||!order.data||invoiceId&&!invoice.data||dpId&&!dp.data)return <State error={error} retry={()=>{void stored.refetch();void order.refetch();if(invoiceId)void invoice.refetch();if(dpId)void dp.refetch();}}/>;
 const kind=stored.data?.summary.kind??rawKind as Kind;const action=id?(mode==='ubah'?'update':mode==='hapus'?'delete':undefined):undefined;
 if(!['advance','allocation'].includes(kind)||id&&!action)return <State error={new Error('Halaman tindakan tidak tersedia.')}/>;
 if(!session.capabilities.write)return <State error={new Error('Pencatatan sedang dinonaktifkan. Riwayat tetap tersedia.')}/>;
 if(action&&stored.data&&!stored.data.actions[action].allowed)return <section className="receiving-section"><h2>{action==='delete'?'Hapus':'Ubah'} belum tersedia</h2><p role="alert">{stored.data.actions[action].reason}</p><Back to={withOrigin('/dp/dokumen/'+id,params.get('from'))}/></section>;
 return <AdvanceForm session={session} order={order.data} kind={kind} stored={stored.data} action={action} invoice={invoice.data} advanceLabel={dp.data?.summary.number} advancePreset={!id?dp.data:undefined} draft={draft} onDraftConsumed={onDraftConsumed} onAccessLost={onAccessLost} onUncertain={onUncertain} onApplied={onApplied}/>;
}
/** One in-flight recovery operation. A 404 is not proof of rollback; only a
 * receipt or the canonical cancellation tombstone can resolve this intent. */
export function Recovery({session,value,onResolved,onCancelled,onAccessLost}:{session:Session;value:Pending;onResolved:(v:Schema['PurchaseApplied'])=>void;onCancelled:(v:Pending)=>void;onAccessLost:()=>void}){
 const[busy,setBusy]=useState(false),[error,setError]=useState(''),[status,setStatus]=useState('Memeriksa permintaan yang sama…');
 const lock=useRef(false),resolved=useRef(false),mounted=useRef(false);
 const run=async(operation:'check'|'retry'|'cancel',signal?:AbortSignal)=>{
  if(lock.current||resolved.current)return;lock.current=true;setBusy(true);setError('');
  try{
   const endpoint=operation==='check'?'/requests/'+value.request_id:operation==='retry'?'/commands':'/cancel-request';
   const result=await call<Schema['MoneyOutcome']>(endpoint,session,signal,operation==='check'?undefined:value.command,operation!=='check');
   if(signal?.aborted||!mounted.current)return;
   if('state'in result){if(result.state!=='cancelled'||result.request_id!==value.request_id)throw new Error('Identitas hasil pemulihan tidak sesuai. Pengiriman baru tetap ditahan.');resolved.current=true;onCancelled(value);}
   else{if(result.document_id!==value.document_id||result.event_id!==value.event_id)throw new Error('Identitas bukti transaksi tidak sesuai. Periksa kembali.');resolved.current=true;onResolved(result);}
  }catch(e){if(signal?.aborted||!mounted.current)return;if(accessChanged(e))onAccessLost();else{setStatus('Hasil belum dipastikan. Pengiriman baru tetap ditahan.');setError(message(e));}}
  finally{lock.current=false;if(mounted.current)setBusy(false);}
 };
 useEffect(()=>{mounted.current=true;const abort=new AbortController();void run('check',abort.signal);return()=>{mounted.current=false;abort.abort();};},[value.request_id]);
 return <section className="receiving-section" aria-busy={busy}><h2>Periksa hasil penyimpanan</h2><p role="status">{status}</p>
 <dl className="receiving-facts"><div><dt>Pesanan</dt><dd>{value.display.order_number}</dd></div><div><dt>Tanggal</dt><dd>{date(value.display.date)}</dd></div><div><dt>Jumlah</dt><dd>{rupiah(value.display.amount_minor)}</dd></div><div><dt>Referensi</dt><dd>{value.display.reference}</dd></div>{value.display.cash_label&&<div><dt>Rekening pembayaran</dt><dd>{value.display.cash_label}</dd></div>}{value.display.dp_label&&<div><dt>DP sumber</dt><dd>{value.display.dp_label}</dd></div>}{value.display.invoice_label&&<div><dt>Tagihan tujuan</dt><dd>{value.display.invoice_label}</dd></div>}</dl>
 {error&&<p role="alert">{error}</p>}<p>Periksa lagi atau kirim ulang permintaan yang sama. Untuk mengubah isian, tutup permintaan lama dahulu. Jika sudah tercatat, detail transaksi akan dibuka; transaksi tidak dibalik.</p>
 <div className="receiving-actions"><button className="btn btn-primary" disabled={busy} onClick={()=>void run('check')}>Periksa lagi</button><button className="btn btn-outline-secondary" disabled={busy} onClick={()=>void run('retry')}>Kirim ulang yang sama</button><button className="btn btn-outline-secondary" disabled={busy} onClick={()=>void run('cancel')}>Perbaiki isian</button></div><details><summary>Identitas permintaan</summary><p>{value.request_id}</p></details></section>;
}
function Workspace({session}:{session:Session}){
 const location=useLocation(),navigate=useNavigate(),cache=useQueryClient();const[lost,setLost]=useState(false),[uncertain,setUncertain]=useState<Pending|InvalidPending|null>(()=>pending(session)),[draft,setDraft]=useState<Pending>();
 const from=new URLSearchParams(location.search).get('from');
 const access=()=>setLost(true);const applied=(ack:Schema['PurchaseApplied'])=>{forget(session);setUncertain(null);setDraft(undefined);cache.removeQueries({queryKey:moneyPrefix(session)});cache.removeQueries({queryKey:['purchasing',...scope(session)]});cache.removeQueries({queryKey:['purchase-list',...scope(session)]});navigate(withOrigin('/dp/dokumen/'+ack.document_id,from),{replace:true});};
 const cancelled=(v:Pending)=>{if(!forget(session)){setUncertain({invalid:true,message:'Permintaan lama sudah ditutup, tetapi catatan browser belum dapat dibersihkan. Pengiriman baru ditahan.'});return;}setDraft(v);setUncertain(null);const c=v.command;navigate(c.action==='create'?path(c.source.order.document_id)+'/baru/'+c.kind:withOrigin('/dp/dokumen/'+c.document_id+'/'+(c.action==='delete'?'hapus':'ubah'),from),{replace:true});};
 usePurchaseShellGuard(lost||!!uncertain);
 if(lost)return <State error={new Error('Akses atau perusahaan berubah. Buka kembali halaman pada perusahaan yang benar.')}/>;
 if(uncertain)return 'invalid'in uncertain?<section className="receiving-section"><h2>Pemulihan perlu diperiksa</h2><p role="alert">{uncertain.message}</p>{uncertain.request_id&&<p>Permintaan: {uncertain.request_id}</p>}<p>Jangan membuat catatan pengganti sebelum hasil permintaan lama dipastikan.</p></section>:<Recovery session={session} value={uncertain} onResolved={applied} onCancelled={cancelled} onAccessLost={access}/>;
 const editor=<Editor key={location.pathname+location.search} session={session} draft={draft} onDraftConsumed={()=>setDraft(undefined)} onAccessLost={access} onUncertain={setUncertain} onApplied={applied}/>;
 return <Routes><Route path="pesanan/:orderId" element={<OrderList session={session} onAccessLost={access}/>}/><Route path="pesanan/:orderId/baru/:kind" element={editor}/><Route path="dokumen/:id/:mode" element={editor}/><Route path="dokumen/:id" element={<Detail session={session} onAccessLost={access}/>}/><Route path="*" element={<State error={new Error('Halaman DP tidak ditemukan.')}/>}/></Routes>;
}
export function AdvancesApplication({parent}:{parent:Session}){
 const bootstrap=useQuery({queryKey:['advances-bootstrap',...scope(parent)],queryFn:({signal})=>call<Session>('/bootstrap',parent,signal)});
 usePurchaseShellGuard(accessChanged(bootstrap.error)||!bootstrap.data&&!!pending(parent)||!!bootstrap.data&&(bootstrap.data.actor_id!==parent.actor_id||bootstrap.data.company_id!==parent.company_id));
 if(!bootstrap.data)return <State error={bootstrap.error} retry={()=>void bootstrap.refetch()}/>;
 const s=bootstrap.data;if(s.actor_id!==parent.actor_id||s.company_id!==parent.company_id||accessChanged(bootstrap.error))return <State error={new Error('Perusahaan atau akses berubah. Buka kembali halaman.')}/>;
 return <Workspace key={scope(s).join(':')} session={s}/>;
}
/** Allocations of one order that name this bill, each with the advance it used. */
async function orderTrail(session:Session,order:string,invoice:string,signal?:AbortSignal):Promise<TrailRow[]>{
 const found:Schema['MoneySummary'][]=[];
 for(let page=1;page<=10;page++){
  const list=await call<Schema['MoneySummaryPage']>('/orders/'+order+'/documents?'+new URLSearchParams({kind:'allocation',q:'',page:String(page),per_page:'100'}),session,signal);
  found.push(...list.items.filter(v=>v.invoice_id===invoice&&v.status==='active'));
  if(!list.pagination.more)break;
 }
 const open=(id:string)=>withOrigin('/pembelian/penyelesaian/dp/dokumen/'+id,'/dokumen/'+invoice+'#jejak-dp'),advances=new Map<string,Promise<Schema['MoneyDetail']>>();
 const read=(id:string)=>{const known=advances.get(id)??call<Schema['MoneyDetail']>('/documents/'+id,session,signal);advances.set(id,known);return known;};
 return inTurn(found,async v=>{const source=(await call<Schema['MoneyDetail']>('/documents/'+v.document_id,session,signal)).command.source.advance;
  return {id:v.document_id,date:v.date,amount:v.amount_minor,allocation:{number:v.number,href:open(v.document_id)},advance:source?{number:(await read(source.document_id)).summary.number,href:open(source.document_id)}:null};});
}
/** Receipt-backed invoice only. Legacy direct invoices cannot use this DP path. */
export function InvoicePayments({session,id,active,fallback=null,actions=null}:{session:Session;id:string;active:boolean;fallback?:ReactNode;/** The bill's own next steps, beside the advance's. */actions?:ReactNode}){
 const bootstrap=useQuery({queryKey:['advances-bootstrap',...scope(session)],queryFn:({signal})=>call<Session>('/bootstrap',session,signal),retry:false});
 const ready=!!bootstrap.data&&bootstrap.data.actor_id===session.actor_id&&bootstrap.data.company_id===session.company_id&&!bootstrap.error&&active;
 const source=useQuery({queryKey:[...moneyPrefix(session),'invoice',id],queryFn:({signal})=>call<Schema['MoneyInvoice']>('/invoices/'+id,session,signal),enabled:ready,retry:false});
 const allocated=source.data?.allocated_minor??'0';
 const trail=useQuery({queryKey:[...moneyPrefix(session),'trail',id,allocated],enabled:ready&&allocated!=='0',queryFn:({signal})=>orderTrail(session,source.data!.order_id,id,signal),retry:false});
 if(!ready||!source.data||source.error)return <>{fallback}{actions&&<div className="receiving-actions">{actions}</div>}</>;
 const v=source.data;
 return <><dl className="receiving-facts"><div><dt>Nilai tagihan</dt><dd>{rupiah(v.gross_minor)}</dd></div><div><dt>DP dialokasikan</dt><dd>{rupiah(v.allocated_minor)}</dd></div><div><dt>Dibayar</dt><dd>{rupiah(v.paid_minor)}</dd></div><div><dt>Sisa utang</dt><dd><strong>{rupiah(v.remaining_minor)}</strong></dd></div></dl>
 <div className="receiving-actions">{actions}{bootstrap.data!.capabilities.write&&v.remaining_minor!=='0'&&<Link className="btn btn-outline-secondary" to={path(v.order_id)+'/baru/allocation?'+new URLSearchParams({invoice:id})}>Alokasikan DP</Link>}</div>
 {allocated!=='0'&&(trail.error?<State error={trail.error} retry={()=>void trail.refetch()}/>:<AdvanceTrail rows={trail.data} allocated={allocated}/>)}</>;
}
