import {waktu} from '../components/waktu';
import {usePurchaseShellGuard} from '../purchasing/usePurchaseShellGuard';
import {LoadingStatus} from '../components/LoadingStatus';
import {sourceReturn,withOrigin} from './navigation';
import {useEffect,useRef,useState} from 'react';
import {useInfiniteQuery,useQuery,useQueryClient} from '@tanstack/react-query';
import {Link,Route,Routes,useLocation,useNavigate,useParams,useSearchParams} from 'react-router-dom';
import {PagedTransactions,useAppendObserver,useMobileList,type TransactionRow} from '../components/PagedTransactions';
import {SupplierMoneyForm} from './SupplierMoneyForm';
import {DirectGoodsForm} from './DirectGoodsForm';
import {SupplierMoneyCashFacts} from './CashFacts';
import {usePreset} from './usePreset';
import {accessChanged,call,date,forget,pending,rupiah,scope,isLegacyPending,type Schema,type Session,type Pending,type InvalidPending} from './api';
const base='/uangsupplier';
const labels={advance_refund:'Pengembalian sisa DP',batch_payment:'Pembayaran beberapa tagihan',single_payment:'Pembayaran tagihan',direct_goods_advance:'Uang muka langsung',direct_goods_allocation:'Alokasi uang muka langsung'};
const kindOf=(v:unknown):Schema['MoneyKind']|undefined=>v==='advance_refund'||v==='batch_payment'?v:undefined;
export const queryPrefix=(s:Session)=>['supplier-money',...scope(s)];
function State({error,retry}:{error?:unknown;retry?:()=>void}){if(!error)return <LoadingStatus/>;return <section className="receiving-section"><p role={error?'alert':'status'}>{error instanceof Error?error.message:'Data belum dapat dimuat.'}</p>{!!error&&retry&&<button className="btn btn-outline-secondary" onClick={retry}>Coba lagi</button>}</section>;}
function backPath(raw:unknown,fallback?:unknown){return sourceReturn(raw,fallback).path;}
function leave(navigate:ReturnType<typeof useNavigate>,to:string,replace=false){const target=sourceReturn(to);if(target.outsideWorkspace)window.location.assign(target.path);else navigate(target.path,{replace});}
/** The header offers this same target, so only one Kembali stays visible. */
function Back({to=base}:{to?:string}){const target=sourceReturn(to),href=(target.outsideWorkspace?'':'/pembelian/penyelesaian')+target.path;
 useEffect(()=>{document.getElementById('page-back')?.setAttribute('href',href);},[href]);
 return target.outsideWorkspace?<a className="btn btn-outline-secondary back-link" href={target.path}>← Kembali</a>:<Link className="btn btn-outline-secondary back-link" to={target.path}>← Kembali</Link>;}
function List({session,access}:{session:Session;access:()=>void}){
 const[params,setParams]=useSearchParams();const kind=kindOf(params.get('kind'));
 return <PagedTransactions<Schema['SupplierMoneySummary']> identity={[...scope(session),'supplier-money',kind??'all']} titleRole="page" filters={<label>Jenis transaksi<select value={kind??''} onChange={e=>{const p=new URLSearchParams(params);if(e.target.value)p.set('kind',e.target.value);else p.delete('kind');p.delete('page');setParams(p);}}><option value="">Semua</option><option value="advance_refund">Pengembalian sisa DP</option><option value="batch_payment">Pembayaran beberapa tagihan</option></select></label>} title="Pembayaran pemasok" description="Uang muka langsung, pengembalian DP dan pembayaran beberapa tagihan. Transaksi baru dicatat dari detail Pemesanan atau Tagihan." empty="Belum ada transaksi yang cocok." onAccessLost={access}
 load={(q,page,size,signal)=>call<Schema['SupplierMoneySummaryPage']>('/documents?'+new URLSearchParams({q,page:String(page),per_page:String(size),...(kind?{kind}:{})}),session,signal)}
 row={(r):TransactionRow=>({id:r.document_id,date:r.date,name:r.supplier.label,number:r.number,amount:r.amount_minor,status:r.status==='deleted'?'Dihapus':r.status==='replaced'?'Diganti':'Aktif',hint:labels[r.kind]+' · '+r.reference,to:base+'/dokumen/'+r.document_id})}/>;
}
function History({session,id,access}:{session:Session;id:string;access:()=>void}){
 const mobile=useMobileList();const[page,setPage]=useState(1),[size,setSize]=useState(20);
 const query=useInfiniteQuery({queryKey:[...queryPrefix(session),'history',id,size,mobile?'append':page],initialPageParam:mobile?1:page,queryFn:({pageParam,signal})=>call<Schema['SupplierMoneyHistoryPage']>('/documents/'+id+'/history?'+new URLSearchParams({page:String(pageParam),per_page:String(size)}),session,signal),getNextPageParam:last=>last.pagination.more?last.pagination.page+1:undefined});
 useEffect(()=>{if(accessChanged(query.error))access();},[query.error]);
 const entries=[...new Map((query.data?.pages.flatMap(p=>p.items)??[]).map(v=>[v.event_id,v])).values()];const last=query.data?.pages.at(-1)?.pagination;
 const sentinel=useAppendObserver(mobile,!!query.hasNextPage,query.isFetching,query.isError,()=>void query.fetchNextPage({cancelRefetch:false}));
 return <section className="receiving-section"><h3>Riwayat perubahan & jurnal</h3>{!query.data?<State error={query.error} retry={()=>void query.refetch()}/>:<><ol className="receiving-history">{entries.map(v=><li key={v.event_id}><strong>Versi {v.revision} · {{create:'Dibuat',update:'Diubah',delete:'Dihapus'}[v.action]}</strong><span>{v.actor_label} · {waktu(v.recorded_at)}</span>{v.reason&&<p>{v.reason}</p>}<div>{v.journal_ids.map(j=><a key={j} href={'/jurnal/'+j}>Buka jurnal</a>)}</div></li>)}</ol><div ref={sentinel} aria-hidden="true"/>{query.isError&&<State error={query.error} retry={()=>void query.refetch()}/>}<div className="receiving-pagination"><label>Tampilkan<select aria-label="Jumlah riwayat perubahan" value={size} onChange={e=>{setSize(Number(e.target.value));setPage(1);}}>{[10,20,50,100].map(n=><option key={n}>{n}</option>)}</select></label>{mobile?query.hasNextPage&&<button disabled={query.isFetching} onClick={()=>void query.fetchNextPage({cancelRefetch:false})}>Muat berikutnya</button>:<><button disabled={page===1||query.isFetching} onClick={()=>setPage(p=>p-1)}>Sebelumnya</button><span>Halaman {page} · {last?.total??0} perubahan</span><button disabled={!last?.more||query.isFetching} onClick={()=>setPage(p=>p+1)}>Berikutnya</button></>}</div></>}</section>;
}
function Detail({session,access}:{session:Session;access:()=>void}){
 const{id}=useParams();const location=useLocation();const q=useQuery({queryKey:[...queryPrefix(session),'document',id],queryFn:({signal})=>call<Schema['SupplierMoneyDetail']>('/documents/'+id,session,signal)});
 useEffect(()=>{if(accessChanged(q.error))access();},[q.error]);
 if(!q.data)return <State error={q.error} retry={()=>void q.refetch()}/>;
 const d=q.data,s=d.summary;
 const returnTo=backPath(location.state?.returnTo??new URLSearchParams(location.search).get('from'),s.kind==='single_payment'?d.sources[0]?.source_path:undefined);
 return <><div className="receiving-heading"><div><span className="eyebrow">{labels[s.kind]}</span><h2>{s.number}</h2><p>{s.supplier.label} · {s.status==='deleted'?'Dihapus':s.status==='replaced'?'Diganti':'Aktif'}</p></div><Back to={backPath(location.state?.returnTo??new URLSearchParams(location.search).get('from'),s.kind==='single_payment'?d.sources[0]?.source_path:undefined)}/></div>{q.isError&&<State error={q.error} retry={()=>void q.refetch()}/>}
 <section className="receiving-section"><dl className="receiving-facts"><div><dt>Tanggal</dt><dd>{date(d.input.date)}</dd></div><div><dt>Jumlah</dt><dd>{rupiah(d.input.amount_minor)}</dd></div><SupplierMoneyCashFacts kind={s.kind} cash={d.cash_account}/><div><dt>Referensi</dt><dd>{d.input.reference}</dd></div></dl>
 <h3>{s.kind==='advance_refund'?'DP sumber':'Alokasi tagihan'}</h3><ul className="receiving-history">{d.sources.map((source,i)=><li key={source.source_path+':'+i}><a href={withOrigin(source.source_path,location.state?.returnTo??new URLSearchParams(location.search).get('from'))}>{source.number}</a><strong>{rupiah(source.amount_minor)}</strong></li>)}</ul>
 <div className="receiving-actions">{(['update','delete']as const).map(key=>session.capabilities.write&&(d.actions[key].allowed?<Link key={key} className={'btn btn-outline-'+(key==='delete'?'danger':'secondary')} to={base+'/dokumen/'+id+'/'+(key==='delete'?'hapus':'ubah')} state={{...location.state,returnTo}}>{key==='delete'?'Hapus':'Ubah'}</Link>:<span key={key} className="receiving-hold">{key==='delete'?'Hapus':'Ubah'}: {d.actions[key].reason}</span>))}{session.capabilities.write&&s.kind==='direct_goods_advance'&&s.status==='active'&&<Link className="btn btn-primary" to={base+'/baru/direct_goods_allocation?'+new URLSearchParams({supplier:s.supplier.value,dp:s.document_id,from:base+'/dokumen/'+id})}>Alokasikan ke Tagihan</Link>}</div></section><History session={session} id={id!} access={access}/></>;
}
function Editor({session,access,uncertain,applied,draft}:{session:Session;access:()=>void;uncertain:(v:Pending)=>void;applied:(v:Schema['PurchaseApplied'])=>void;draft?:Pending}){
 const{id,kind:rawKind,mode}=useParams();const navigate=useNavigate(),location=useLocation();
 const q=useQuery({queryKey:[...queryPrefix(session),'document',id],queryFn:({signal})=>call<Schema['SupplierMoneyDetail']>('/documents/'+id,session,signal),enabled:!!id});
 const preset=usePreset(session,!id&&!draft,rawKind,access);
 const leaveForm=()=>leave(navigate,backPath(location.state?.returnTo??new URLSearchParams(location.search).get('from'),'/tagihan'));
 useEffect(()=>{if(accessChanged(q.error))access();},[q.error]);
 if(id&&!q.data)return <State error={q.error} retry={()=>void q.refetch()}/>;
 if(q.data&&'cash_label_origin'in q.data)return <State error={new Error('Transaksi ini dapat dibaca melalui detail; koreksi belum tersedia pada formulir lama.')}/>;

 const directKind=rawKind==='direct_goods_advance'||rawKind==='direct_goods_allocation'?rawKind:undefined;
 const kind=q.data?.summary.kind??kindOf(rawKind)??directKind;const action=id?(mode==='ubah'?'update':mode==='hapus'?'delete':undefined):undefined;
 if(!kind||id&&!action)return <State error={new Error('Tindakan tidak tersedia.')}/>;
 if(kind==='direct_goods_advance'||kind==='direct_goods_allocation'){
  if(id||action)return <State error={new Error('Koreksi jenis transaksi ini belum tersedia.')}/>;
  if(preset.loading)return <State/>;
  return <DirectGoodsForm session={session} kind={kind} draft={draft} onAccessLost={access} onUncertain={uncertain} onApplied={applied} onCancel={leaveForm} preset={preset.value}/>;
 }
 if(draft&&!isLegacyPending(draft))return <State error={new Error('Permintaan tersimpan memakai jenis transaksi berbeda. Buka kembali pemulihan yang sesuai.')}/>;

 if(preset.loading)return <State/>;
 return <SupplierMoneyForm session={session} kind={kind} stored={q.data} action={action} draft={draft&&isLegacyPending(draft)?draft:undefined} onAccessLost={access} onUncertain={uncertain} onApplied={applied} onCancel={()=>kind==='single_payment'?leave(navigate,backPath(location.state?.returnTo??new URLSearchParams(location.search).get('from'),q.data?.sources[0]?.source_path)):id?navigate(base+'/dokumen/'+id,{state:location.state}):leaveForm()} preset={preset.value}/>;
}
export function SupplierMoneyRecovery({session,value,resolved,cancelled,access}:{session:Session;value:Pending;resolved:(v:Schema['PurchaseApplied'])=>void;cancelled:(v:Pending)=>void;access:()=>void}){
 const[busy,setBusy]=useState(false),[error,setError]=useState('');const lock=useRef(false),done=useRef(false),mounted=useRef(false);
 const run=async(operation:'check'|'retry'|'cancel',signal?:AbortSignal)=>{
  if(lock.current||done.current)return;lock.current=true;setBusy(true);setError('');
  try{const result=await call<Schema['SupplierMoneyOutcome']>(operation==='check'?'/requests/'+value.request_id:operation==='retry'?'/commands':'/cancel-request',session,signal,operation==='check'?undefined:value.command,operation!=='check');if(signal?.aborted||!mounted.current)return;
   if('state'in result){if(result.state!=='cancelled'||result.request_id!==value.request_id)throw new Error('Identitas penutupan permintaan tidak sesuai. Pengiriman baru tetap ditahan.');done.current=true;cancelled(value);}
   else{if(result.document_id!==value.document_id||result.event_id!==value.event_id||result.revision!==value.command.revision+1||!result.number)throw new Error('Bukti transaksi tidak sesuai. Pengiriman baru tetap ditahan.');done.current=true;resolved(result);}
  }catch(e){if(signal?.aborted||!mounted.current)return;if(accessChanged(e))access();else setError(e instanceof Error?e.message:'Hasil belum dapat dipastikan.');}
  finally{lock.current=false;if(mounted.current)setBusy(false);}
 };
 useEffect(()=>{mounted.current=true;const abort=new AbortController();void run('check',abort.signal);return()=>{mounted.current=false;abort.abort();};},[value.request_id]);
 return <section className="receiving-section" aria-busy={busy}><h2>Periksa hasil penyimpanan</h2><p role="status">Pengiriman baru ditahan sampai permintaan ini dipastikan.</p><dl className="receiving-facts"><div><dt>Transaksi</dt><dd>{value.display.label}</dd></div><div><dt>Tanggal</dt><dd>{date(value.display.date)}</dd></div><div><dt>Jumlah</dt><dd>{rupiah(value.display.amount_minor)}</dd></div><div><dt>Referensi</dt><dd>{value.display.reference}</dd></div></dl>{error&&<p role="alert">{error}</p>}<p>Periksa hasil yang sama. Kirim ulang hanya memakai isian dan identitas yang tersimpan. Perbaiki isian menutup permintaan lama terlebih dahulu dan tidak membalik transaksi yang sudah tercatat.</p><div className="receiving-actions"><button disabled={busy} onClick={()=>void run('check')}>Periksa lagi</button><button disabled={busy} onClick={()=>void run('retry')}>Kirim ulang yang sama</button><button disabled={busy} onClick={()=>void run('cancel')}>Perbaiki isian</button></div><details><summary>Identitas permintaan</summary><p>{value.request_id}</p></details></section>;
}
function Workspace({session}:{session:Session}){
 const location=useLocation(),navigate=useNavigate(),cache=useQueryClient();const[lost,setLost]=useState(false),[held,setHeld]=useState<Pending|InvalidPending|null>(()=>pending(session)),[draft,setDraft]=useState<Pending>();
 useEffect(()=>{if(location.pathname===base)setDraft(undefined);},[location.pathname]);
 const access=()=>setLost(true);
 const applied=(v:Schema['PurchaseApplied'])=>{const known=cache.getQueryData<Schema['SupplierMoneyDetail']>([...queryPrefix(session),'document',v.document_id]);const single=known?.summary.kind==='single_payment'||!!held&&!('invalid'in held)&&held.command.kind==='single_payment';const target=backPath(location.state?.returnTo??new URLSearchParams(location.search).get('from'),known?.sources[0]?.source_path??base+'/dokumen/'+v.document_id);if(!forget(session)){setHeld({invalid:true,message:'Transaksi sudah tercatat, tetapi catatan browser belum dapat dibersihkan. Jangan buat pengganti.'});return;}setHeld(null);setDraft(undefined);cache.removeQueries({queryKey:queryPrefix(session)});void cache.invalidateQueries({queryKey:['purchasing',...scope(session)]});void cache.invalidateQueries({queryKey:['purchase-list',...scope(session)]});if(single)leave(navigate,target,true);else navigate(base+'/dokumen/'+v.document_id,{replace:true,state:{...location.state,returnTo:location.state?.returnTo??new URLSearchParams(location.search).get('from')??undefined}});};
 const cancelled=(v:Pending)=>{const returnTo=backPath(location.state?.returnTo??new URLSearchParams(location.search).get('from'));if(!forget(session)){setHeld({invalid:true,message:'Permintaan sudah ditutup, tetapi catatan browser belum dapat dibersihkan. Pengiriman baru ditahan.'});return;}setHeld(null);setDraft(v);navigate(v.command.action==='create'?base+'/baru/'+v.command.kind:base+'/dokumen/'+v.document_id+'/'+(v.command.action==='delete'?'hapus':'ubah'),{replace:true,state:{...location.state,returnTo}});};
 usePurchaseShellGuard(lost||!!held);
 if(lost)return <State error={new Error('Akses atau perusahaan berubah. Buka kembali halaman pada perusahaan yang benar.')}/>;
 if(held)return 'invalid'in held?<section className="receiving-section"><h2>Pemulihan perlu diperiksa</h2><p role="alert">{held.message}</p>{held.request_id&&<p>Permintaan: {held.request_id}</p>}<p>Jangan membuat transaksi pengganti sebelum hasil lama dipastikan.</p></section>:<SupplierMoneyRecovery session={session} value={held} resolved={applied} cancelled={cancelled} access={access}/>;
 const editor=<Editor key={location.pathname+(draft?.request_id??'')} session={session} access={access} uncertain={setHeld} applied={applied} draft={draft}/>;
 return <Routes><Route index element={<List session={session} access={access}/>}/><Route path="baru/:kind" element={editor}/><Route path="dokumen/:id/:mode" element={editor}/><Route path="dokumen/:id" element={<Detail session={session} access={access}/>}/><Route path="*" element={<State error={new Error('Halaman transaksi pemasok tidak ditemukan.')}/>}/></Routes>;
}
export function SupplierMoneyApplication({parent}:{parent:Session}){
 const q=useQuery({queryKey:['supplier-money-bootstrap',...scope(parent)],queryFn:({signal})=>call<Session>('/bootstrap',parent,signal)});
 usePurchaseShellGuard(accessChanged(q.error)||!q.data&&!!pending(parent)||!!q.data&&(q.data.actor_id!==parent.actor_id||q.data.company_id!==parent.company_id));
 if(!q.data)return <State error={q.error} retry={()=>void q.refetch()}/>;
 if(q.data.actor_id!==parent.actor_id||q.data.company_id!==parent.company_id||accessChanged(q.error))return <State error={new Error('Perusahaan atau akses berubah. Buka kembali halaman.')}/>;
 return <Workspace key={scope(q.data).join(':')} session={q.data}/>;
}
