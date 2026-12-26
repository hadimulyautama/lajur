import {waktu} from '../components/waktu';
import {AssetReceiptForm} from './AssetReceiptForm';
import {SourceDocument226,sourceDocumentPath} from './SourceDocument226';
import {usePurchaseNavigation} from './usePurchaseNavigation';
import {purchaseParent,returnOrigin} from './purchase-stage';
import {useKnownKind} from './knownKind';
import {keepsReport,reportEntry} from './reportEntry';
import {assetStage,usePaymentSources} from './assetContext';
import {originHref,sourceReturn,withOrigin} from '../supplier-money/navigation';
import {usePurchaseShellGuard} from './usePurchaseShellGuard';
import {usePurchaseDocumentEvidence} from './usePurchaseDocumentEvidence';
import {LoadingStatus} from '../components/LoadingStatus';
import {RecoveryHold,missingRecovery} from '../components/RecoveryHold';
import {SupplierMoneyApplication} from '../supplier-money/App';
import {AdvancesApplication,InvoicePayments} from '../advances/App';
import {useEffect,useLayoutEffect,useRef,useState} from 'react';
import {QueryClient,QueryClientProvider,useInfiniteQuery,useQuery} from '@tanstack/react-query';
import {useWorkspaceRouter} from './workspace-router';
import {RouterProvider,Link,Routes,Route,useLocation,useNavigate,useParams,useSearchParams} from 'react-router-dom';
import {PagedTransactions,useMobileList,useAppendObserver,type TransactionRow} from '../components/PagedTransactions';
import {ChoiceAccessChanged,type LoadChoices} from '../components/SearchSelect';
import {DocumentForm} from './DocumentForm';
import {openSources} from './openSources';
import {readDefaults} from '../settings/defaultsApi';
import {creditIssue,readCredit} from '../settings/creditDefaultApi';
import {ApiError,accessChanged,amount,call,date,forget,pending,rupiah,scope,type Kind,type Pending,type InvalidPending,type Schema,type Session,type Stored} from './api';
import '../receiving/receiving.scss';
const labels:Record<Kind,string>={invoice:'Tagihan',return:'Retur',refund:'Refund'};
const routes:Record<Kind,string>={invoice:'/tagihan',return:'/retur',refund:'/refund'};
const kindOf=(v:unknown):Kind|undefined=>typeof v==='string'&&['invoice','return','refund'].includes(v)?v as Kind:undefined;
const message=(e:unknown)=>e instanceof Error?e.message:'Data belum dapat dimuat.';
const client=new QueryClient({defaultOptions:{queries:{retry:false,staleTime:0,gcTime:300000,refetchOnWindowFocus:true},mutations:{retry:false}}});
function refreshApplied(session:Session,id:string){
 // An ACK carries the new revision, not a full detail snapshot. Discard the
 // old detail before navigation so immediate Ubah/Hapus cannot use revision n-1.
 client.removeQueries({queryKey:['purchasing',...scope(session),'document',id],exact:true});
 void client.invalidateQueries({queryKey:['purchasing',...scope(session)]});
 void client.invalidateQueries({queryKey:['purchase-list',...scope(session)]});
}
/** The server shell says whether supplier payments are switched on. */
const supplierMoney=()=>!!document.querySelector('[data-supplier-money]');
function State({error,retry}:{error?:unknown;retry?:()=>void}){return error?<div role="alert" className="receiving-error">{message(error)}{retry&&<button type="button" className="btn btn-outline-secondary" onClick={retry}>Coba lagi</button>}</div>:<LoadingStatus/>;}
function returnPath(raw:unknown,fallback='/tagihan'){
 if(typeof raw!=='string'||raw.length>1400)return fallback;
 try{const u=new URL(raw,'https://return.invalid');if(u.origin==='https://return.invalid'&&(/^\/(tagihan|retur|refund)$/.test(u.pathname)||/^\/sumber\/(invoice|return|refund)$/.test(u.pathname)||/^\/dokumen\/[0-9a-f-]{36}$/.test(u.pathname))&&[...u.searchParams.keys()].every(k=>['q','page','per_page'].includes(k)))return u.pathname+u.search;}catch{/* untrusted navigation state */}
 return fallback;
}
/** The page this one was opened from. A page is never its own parent. */
function parentPath(location:{pathname:string;state:unknown},fallback:string){
 const path=returnPath((location.state as {returnTo?:unknown}|null)?.returnTo,fallback);
 return path.split('?')[0]===location.pathname?fallback:path;
}
/** Going back restores what the parent page itself was opened from. */
const parentState=(state:unknown)=>(state as {parent?:unknown}|null)?.parent;
const mode=/^\/dokumen\/[^/]+\/(?:ubah|hapus|duplikat)$/;
function Back({to,state}:{to?:string;state?:unknown}){const location=useLocation();return <Link className="btn btn-outline-secondary back-link" to={to??parentPath(location,'/tagihan')} state={state??parentState(location.state)}>← Kembali</Link>;}
export function Recovery({session,value,resolved,onAccessLost}:{session:Session;value:Pending|InvalidPending;resolved:(ack:Schema['PurchaseApplied'])=>void;onAccessLost:()=>void}){
 const[busy,setBusy]=useState(false),[error,setError]=useState('');
 const check=async()=>{if(busy||'invalid'in value)return;setBusy(true);setError('');try{const ack=await call<Schema['PurchaseApplied']>('/requests/'+value.request_id,session);if(ack.document_id!==value.document_id||ack.event_id!==value.event_id)throw new Error('Status tidak cocok; jangan membuat ulang transaksi.');forget(session);resolved(ack);}catch(e){if(accessChanged(e))onAccessLost();setError(e instanceof ApiError&&e.status===404?'Belum ditemukan. Ini belum membuktikan Simpan gagal; periksa lagi setelah proses selesai, tanpa membuat transaksi baru.':message(e));}finally{setBusy(false);}};
 if('invalid'in value)return <RecoveryHold value={value}/>;
 return <section role="alert" className="receiving-error"><h2>Periksa hasil Simpan</h2><p>Permintaan yang sama sedang diperiksa. Meninggalkan halaman tidak membatalkan proses Simpan.</p><button type="button" className="btn btn-primary" disabled={busy} onClick={()=>void check()}>{busy?'Memeriksa…':'Periksa status'}</button>{error&&<p>{error}</p>}</section>;
}
function status(row:Schema['PurchaseDocumentSummary']){
 if(row.status==='deleted')return'Dihapus';if(row.status==='replaced')return'Dikoreksi';
 if(row.kind==='invoice')return row.remaining_minor==='0'?'Lunas':row.remaining_minor===row.total_minor?'Belum dibayar':'Dibayar sebagian';
 if(row.kind==='return')return row.remaining_minor==='0'?'Refund selesai':row.remaining_minor===row.total_minor?'Menunggu refund':'Refund sebagian';return'Dicatat';
}
const partial=(r:Schema['PurchaseDocumentSummary'])=>r.kind!=='refund'&&r.status==='active'&&r.remaining_minor!=='0'&&r.remaining_minor!==r.total_minor?' · sisa '+rupiah(r.remaining_minor):'';
/** Straight to the purchase of a return, or to the return of a refund. */
function origin(r:Schema['PurchaseDocumentSummary']):TransactionRow['source']{
 const path=r.source&&sourceDocumentPath({...r.source,number:r.source_number}),base='/pembelian/penyelesaian';
 if(!path)return undefined;
 const label=(r.kind==='refund'?'Buka retur asal ':'Buka tagihan asal ')+r.source_number;
 return path.startsWith(base+'/')?{label,to:path.slice(base.length)}:{label,href:path};
}
function List({session,kind,onAccessLost}:{session:Session;kind:Kind;onAccessLost:()=>void}){
 const location=useLocation(),here={returnTo:location.pathname+location.search};
 const render=(r:Schema['PurchaseDocumentSummary']):TransactionRow=>({id:r.document_id,date:r.date,name:r.supplier.label,number:r.number,amount:r.total_minor,status:status(r),hint:r.kind==='invoice'?(r.origin==='direct'?'Tagihan langsung':'Dari penerimaan')+' · '+r.source_number+partial(r):origin(r)?((r.origin==='asset'?'Aset tetap':'Barang')+partial(r)):(r.kind==='refund'?'Retur ':r.origin==='asset'?'Aset tetap · Tagihan ':'Tagihan ')+r.source_number+partial(r),source:origin(r),...r.origin==='direct'?{href:r.detail_path}:{to:'/dokumen/'+r.document_id}});
 const action=kind==='invoice'?<div className="receiving-actions"><a className="btn btn-outline-secondary" href="/pembelian/tagihan/baru">＋ Tagihan langsung</a>{supplierMoney()&&<Link className="btn btn-outline-secondary" to="/uangsupplier/baru/direct_goods_advance?from=/pembelian/penyelesaian/tagihan">＋ DP pembelian langsung</Link>}<Link className="btn btn-primary" to="/sumber/invoice" state={here}>Tagih penerimaan</Link></div>:<Link className="btn btn-primary" to={'/sumber/'+kind} state={here}>＋ {kind==='return'?'Catat retur':'Terima refund'}</Link>;
 const refunds=kind==='return'&&<Link className="btn btn-outline-secondary" to="/refund">Riwayat refund</Link>;
 return <PagedTransactions identity={[...scope(session),'documents',kind]} titleRole="page" title={kind==='refund'?'Riwayat refund':labels[kind]+' Pembelian'} description={kind==='invoice'?'Tagihan langsung dan dari penerimaan berada dalam daftar yang sama.':kind==='return'?'Nilai barang dan aset tetap yang dikembalikan menjadi kredit pemasok sampai uangnya diterima.':'Uang yang sudah diterima dari pemasok atas retur barang dan aset tetap.'} action={refunds?<div className="receiving-actions">{refunds}{session.capabilities.write&&action}</div>:session.capabilities.write?action:undefined} empty="Belum ada transaksi yang cocok." onAccessLost={onAccessLost}
  load={(q,page,size,signal)=>call<Schema['PurchaseDocumentPage']>('/documents?'+new URLSearchParams({kind,q,page:String(page),per_page:String(size)}),session,signal)} row={render}/>;
}
function Sources({session,onAccessLost}:{session:Session;onAccessLost:()=>void}){
 const params=useParams(),location=useLocation();const kind=kindOf(params.kind);const [done,setDone]=useState(false),[,setQuery]=useSearchParams();const open=useRef(openSources(source=>source.kind!=='asset_invoice')),closed=useRef(openSources(()=>true,true));if(!kind)return <State error={new Error('Jenis transaksi tidak tersedia.')}/>;
 return <PagedTransactions identity={[...scope(session),'sources',kind,done?'selesai':'terbuka']} title={kind==='invoice'?done?'Penerimaan selesai atau ditahan':'Pilih penerimaan':kind==='return'?'Pilih tagihan':'Pilih retur'} description={kind==='invoice'?done?'Tidak dapat ditagih lagi; alasannya tertulis di tiap baris. Buka untuk melihat isinya.':'Hanya penerimaan yang belum ditagih penuh.':kind==='return'?'Hanya tagihan yang barangnya belum diretur penuh. Retur aset tetap dicatat dari detail tagihan asetnya.':'Hanya retur yang uangnya belum diterima penuh.'} action={<div className="receiving-actions">{kind==='invoice'&&<button type="button" className="btn btn-outline-secondary" onClick={()=>{setDone(v=>!v);setQuery(p=>{const next=new URLSearchParams(p);next.delete('page');return next;},{replace:true});}}>{done?'Lihat yang belum ditagih':'Lihat yang sudah selesai'}</button>}<Back to={parentPath(location,routes[kind])}/></div>} empty={kind==='invoice'?done?'Belum ada penerimaan yang selesai.':'Tidak ada penerimaan yang menunggu tagihan.':kind==='return'?'Tidak ada tagihan yang barangnya masih bisa diretur.':'Tidak ada retur yang menunggu refund.'} onAccessLost={onAccessLost}
  load={(q,page,size,signal)=>{const read=(at:number,count:number)=>call<Schema['PurchaseSourcePage']>('/sources?'+new URLSearchParams({kind,q,page:String(at),per_page:String(count)}),session,signal);return (done?closed:open).current(q,page,size,read);}}
  row={r=>done?{id:r.document_id,date:r.source_on,name:r.supplier.label,number:r.number,amount:r.available_minor,amountText:r.available_minor==='0'?'—':undefined,status:'Tidak dapat ditagih',hint:r.hold_reason??undefined,href:'/pembelian/penerimaan/'+r.document_id}:({id:r.document_id,date:r.source_on,name:r.supplier.label,number:r.number,amount:r.available_minor,status:kind==='invoice'?'Belum ditagih':kind==='return'?'Bisa diretur':'Menunggu refund',to:'/baru/'+kind+'/'+r.document_id})}/>;
}
function Editor({session,onUncertain,onAccessLost}:{session:Session;onUncertain:()=>void;onAccessLost:()=>void}){
 const{id,mode,sourceId,kind:rawKind}=useParams();const location=useLocation(),navigate=useNavigate();
 const detailReady=useRef(false),sourceReady=useRef(false);
 const detail=useQuery({queryKey:['purchasing',...scope(session),'document',id],queryFn:({signal})=>call<Schema['PurchaseDetail']>('/documents/'+id,session,signal),enabled:!!id,refetchOnWindowFocus:false,refetchOnReconnect:false});
 if(detail.data&&!detail.isFetching)detailReady.current=true;
 const kind=id?detail.data?.document.kind:kindOf(rawKind);const duplicate=mode==='duplikat';const editing=!!id&&!duplicate;
 const parentId=sourceId??detail.data?.document.source.document_id;
 const source=useQuery({queryKey:['purchasing',...scope(session),'source',kind,parentId],queryFn:({signal})=>call<Schema['PurchaseSource']>('/sources/'+parentId+'?'+new URLSearchParams({kind:kind!}),session,signal),enabled:!!kind&&!!parentId&&!editing,refetchOnWindowFocus:false,refetchOnReconnect:false});
 if(source.data&&!source.isFetching)sourceReady.current=true;
 // Only a convenience: without a mapping, or without its read right, the field starts empty.
 const mapping=useQuery({queryKey:['purchasing',...scope(session),'default-accounts',kind],queryFn:async({signal})=>{if(kind==='invoice')return {account:(await readDefaults(session,signal)).purchase_defaults?.payable_account??null,issue:null};const credit=await readCredit(session,signal);return {account:credit.valid?credit.account:null,issue:credit.issue};},enabled:(kind==='invoice'||kind==='return')&&!id,retry:false,refetchOnWindowFocus:false,refetchOnReconnect:false});
 const error=detail.error??source.error;useEffect(()=>{if(accessChanged(error))onAccessLost();},[error]);
 if(id&&(!detail.data||!detailReady.current))return <State error={detail.error} retry={()=>void detail.refetch()}/>;
 if(!kind)return <State error={new Error('Jenis transaksi tidak tersedia.')}/>;
 if(!session.capabilities.write)return <State error={new Error('Akses pencatatan tidak tersedia.')}/>;
 const action=mode==='hapus'?'delete':mode==='ubah'?'update':undefined;
 if(id){const key=duplicate?'duplicate':action;if(!key||!detail.data!.actions[key].allowed)return <><State error={new Error(key?detail.data!.actions[key].reason??'Tindakan tidak tersedia.':'Tindakan tidak tersedia.')}/><Back to={'/dokumen/'+id} state={location.state}/></>;}
 const origin=returnOrigin(location.pathname,location.search);
 const selected=editing?detail.data!.document.source:source.data;if(!selected||!editing&&!sourceReady.current)return <State error={source.error} retry={()=>void source.refetch()}/>;
 if(mapping.isLoading)return <State/>;
 if(!editing&&!selected.can_create)return <><State error={new Error(selected.hold_reason??'Sumber tidak tersedia.')}/>{origin?<a className="btn btn-outline-secondary back-link" href={origin}>← Kembali</a>:<Back to={parentPath(location,'/sumber/'+kind)}/>}</>;
 let initial:Stored['input']|undefined;
 if(duplicate){const old=detail.data!.document.input;initial=old.kind==='invoice'?{...old,invoice_on:session.today,due_on:null,vendor_number:''}:old.kind==='return'?{...old,returned_on:session.today}:{...old,refunded_on:session.today};}
 const loadAccounts:LoadChoices=async(q,page,signal)=>{try{return await call<Schema['ChoicePage']>('/choices?'+new URLSearchParams({kind:kind==='invoice'?'payable_account':kind==='return'?'vendor_credit_account':'cash_account',q,page:String(page)}),session,signal);}catch(e){if(accessChanged(e)){onAccessLost();throw new ChoiceAccessChanged();}throw e;}};
 const loadGainAccounts:LoadChoices=async(q,page,signal)=>{try{return await call<Schema['ChoicePage']>('/choices?'+new URLSearchParams({kind:'asset_gain_account',q,page:String(page)}),session,signal);}catch(e){if(accessChanged(e)){onAccessLost();throw new ChoiceAccessChanged();}throw e;}};
 return <DocumentForm key={[id,mode,selected.document_id,selected.version_id,detail.data?.document.revision].join(':')} session={session} kind={kind} source={selected} stored={editing?detail.data!.document:undefined} action={action} initial={initial} defaultAccount={mapping.data?.account??undefined} accountNote={kind!=='return'||id?undefined:mapping.error?'Pengaturan akun kredit pemasok belum dapat dibaca. Muat ulang halaman, atau pilih akun untuk retur ini.':mapping.data?.issue?creditIssue[mapping.data.issue]:undefined} loadAccounts={loadAccounts} loadGainAccounts={loadGainAccounts} onUncertain={onUncertain} onAccessLost={onAccessLost}
  onCancel={()=>origin?window.location.assign(origin):id?navigate('/dokumen/'+id,{state:location.state}):navigate(parentPath(location,'/sumber/'+kind),{state:parentState(location.state)})} onApplied={ack=>{refreshApplied(session,ack.document_id);navigate('/dokumen/'+ack.document_id,{replace:true,state:location.state});}}/>;
}
function History({session,id,onAccessLost}:{session:Session;id:string;onAccessLost:()=>void}){
 const mobile=useMobileList();const[page,setPage]=useState(1),[size,setSize]=useState(20);
 const query=useInfiniteQuery({queryKey:['purchasing',...scope(session),'history',id,size,mobile?'append':page],initialPageParam:mobile?1:page,queryFn:({pageParam,signal})=>call<Schema['PurchaseHistoryPage']>('/documents/'+id+'/history?'+new URLSearchParams({page:String(pageParam),per_page:String(size)}),session,signal),getNextPageParam:last=>last.pagination.more?last.pagination.page+1:undefined});
 useEffect(()=>{if(accessChanged(query.error))onAccessLost();},[query.error]);
 const entries=[...new Map((query.data?.pages.flatMap(p=>p.items)??[]).map(v=>[v.event_id,v])).values()];const last=query.data?.pages.at(-1)?.pagination;
 const sentinel=useAppendObserver(mobile,!!query.hasNextPage,query.isFetching,query.isError,()=>void query.fetchNextPage({cancelRefetch:false}));
 return <section className="receiving-section"><h3>Riwayat perubahan</h3>{!query.data?<State error={query.error} retry={()=>void query.refetch()}/>:<><ol className="receiving-history">{entries.map(h=><li key={h.event_id}><strong>Versi {h.revision} · {{create:'Dibuat',update:'Diubah',delete:'Dihapus'}[h.action]}</strong><span>{h.actor_label} · {waktu(h.recorded_at)}</span><p>{h.reason||'Pencatatan awal'}</p><div>{h.journal_ids.map(j=><a key={j} href={'/jurnal/'+j}>Buka jurnal</a>)}</div>{h.stock_document_ids.length>0&&<small>{h.stock_document_ids.length} catatan stok tertaut</small>}</li>)}</ol><div ref={sentinel} aria-hidden="true"/>{query.isError&&<State error={query.error} retry={()=>void query.refetch()}/>}<div className="receiving-pagination"><label>Tampilkan<select value={size} onChange={e=>{setSize(Number(e.target.value));setPage(1);}}>{[10,20,50,100].map(n=><option key={n}>{n}</option>)}</select></label><span>{last?.total??0} perubahan</span>{mobile?<button className="btn btn-outline-secondary" disabled={!query.hasNextPage||query.isFetching} onClick={()=>void query.fetchNextPage({cancelRefetch:false})}>{query.isFetching?'Memuat…':query.hasNextPage?'Muat berikutnya':'Semua ditampilkan'}</button>:<><button className="btn btn-outline-secondary" disabled={page<=1||query.isFetching} onClick={()=>setPage(p=>p-1)}>Sebelumnya</button><span>Halaman {page}</span><button className="btn btn-outline-secondary" disabled={!last?.more||query.isFetching} onClick={()=>setPage(p=>p+1)}>Berikutnya</button></>}</div></>}</section>;
}
function PaymentHistory({session,id,onAccessLost}:{session:Session;id:string;onAccessLost:()=>void}){
 const location=useLocation();const[params,setParams]=useSearchParams();
 const rawPage=params.get('pay_page'),rawSize=params.get('pay_per_page');
 const page=rawPage&&/^[1-9][0-9]{0,5}$/.test(rawPage)&&Number(rawPage)<=100000?Number(rawPage):1;
 const size=rawSize&&['10','20','50','100'].includes(rawSize)?Number(rawSize):20;
 const setPage=(next:number|((p:number)=>number))=>{const p=new URLSearchParams(params);p.set('pay_page',String(typeof next==='function'?next(page):next));setParams(p,{replace:true});};
 const setSize=(next:number)=>{const p=new URLSearchParams(params);p.set('pay_per_page',String(next));p.delete('pay_page');setParams(p,{replace:true});};
 const returnTo=location.pathname+location.search+'#riwayat-pembayaran';
 const mobile=useMobileList();
 const query=useInfiniteQuery({queryKey:['purchasing',...scope(session),'payments',id,size,mobile?'append':page],initialPageParam:mobile?1:page,queryFn:({pageParam,signal})=>call<Schema['PurchasePaymentPage']>('/documents/'+id+'/payments?'+new URLSearchParams({page:String(pageParam),per_page:String(size)}),session,signal),getNextPageParam:last=>last.pagination.more?last.pagination.page+1:undefined});
 useEffect(()=>{if(accessChanged(query.error))onAccessLost();},[query.error]);
 const sentinel=useAppendObserver(mobile,!!query.hasNextPage,query.isFetching,query.isError,()=>void query.fetchNextPage({cancelRefetch:false}));
 const rows=[...new Map((query.data?.pages.flatMap(p=>p.items)??[]).map(v=>[v.id,v])).values()];const last=query.data?.pages.at(-1)?.pagination;
 return <section className="receiving-section"><h3 id="riwayat-pembayaran">Riwayat pembayaran</h3>{!query.data?<State error={query.error} retry={()=>void query.refetch()}/>:<>
  {!rows.length?<p>Belum ada pembayaran.</p>:<ol className="receiving-history">{rows.map(p=><li key={p.id}><strong>{p.kind==='payment'?'Pembayaran':'Pembalik pembayaran'} · {rupiah(p.amount_minor)}</strong><span>{date(p.date)} · {p.cash.value} · {p.cash.label}</span><span>{p.actor_label}</span><p>{p.reference||'Tanpa referensi tambahan'}</p><div><a href={'/jurnal/'+p.journal_id}>Buka jurnal</a>{p.parent&&<a href={p.parent.detail_path}>Pembayaran gabungan {p.parent.number}</a>}{p.single&&<><Link to={'/uangsupplier/dokumen/'+p.single.document_id} state={{returnTo}}>Buka pembayaran</Link>{p.single.status==='corrected'&&<span>Dikoreksi</span>}{session.capabilities.write&&p.single.can_update&&<Link to={'/uangsupplier/dokumen/'+p.single.document_id+'/ubah'} state={{returnTo}}>Ubah pembayaran</Link>}{session.capabilities.write&&p.single.can_delete&&<Link to={'/uangsupplier/dokumen/'+p.single.document_id+'/hapus'} state={{returnTo}}>Hapus pembayaran</Link>}</>}{!p.single&&session.capabilities.write&&p.can_delete&&<a href={'/pembelian/pembayaran/'+p.id+'/hapus'}>Hapus pembayaran</a>}</div>{p.hold_reason&&<small>{p.hold_reason}</small>}</li>)}</ol>}
  {query.isError&&<State error={query.error} retry={()=>void query.refetch()}/>}<div ref={sentinel} aria-hidden="true"/>
  <div className="receiving-pagination"><label>Tampilkan<select aria-label="Jumlah riwayat pembayaran" value={size} onChange={e=>setSize(Number(e.target.value))}>{[10,20,50,100].map(n=><option key={n}>{n}</option>)}</select></label><span>{last?.total??0} kejadian</span>{mobile?<button className="btn btn-outline-secondary" disabled={!query.hasNextPage||query.isFetching} onClick={()=>void query.fetchNextPage({cancelRefetch:false})}>{query.isFetching?'Memuat…':query.hasNextPage?'Muat berikutnya':'Semua ditampilkan'}</button>:<><button className="btn btn-outline-secondary" disabled={page<=1||query.isFetching} onClick={()=>setPage(p=>p-1)}>Sebelumnya</button><span>Halaman {page}</span><button className="btn btn-outline-secondary" disabled={!last?.more||query.isFetching} onClick={()=>setPage(p=>p+1)}>Berikutnya</button></>}</div>
 </>}</section>;
}
function Detail({session,onAccessLost}:{session:Session;onAccessLost:()=>void}){
 const{id}=useParams();const location=useLocation();const query=useQuery({queryKey:['purchasing',...scope(session),'document',id],queryFn:({signal})=>call<Schema['PurchaseDetail']>('/documents/'+id,session,signal)});
 useEffect(()=>{if(accessChanged(query.error))onAccessLost();},[query.error]);
 if(!query.data)return <State error={query.error} retry={()=>void query.refetch()}/>;
 const d=query.data,s=d.summary,record=d.document,source=record.source;
 const write=session.capabilities.write,invoice=s.kind==='invoice',active=s.status==='active';
 const documentAction=(key:'update'|'delete'|'duplicate',label:string,path:string)=>write&&d.actions[key].allowed&&<Link className={'btn btn-outline-'+(key==='delete'?'danger':'secondary')} to={'/dokumen/'+id+'/'+path} state={location.state}>{label}</Link>;
 // One sentence per reason. A copy that has nothing left to copy needs no explanation.
 const held=new Map<string,string[]>();
 if(write&&active)for(const[key,label]of[['update','Ubah'],['delete','Hapus']]as const){const v=d.actions[key];if(!v.allowed&&v.reason)held.set(v.reason,[...held.get(v.reason)??[],label]);}
 const billed=(item?:Schema['PurchaseSourceItem'],quantity?:string)=>item&&item.quantity===quantity?' · '+rupiah(item.value_minor):'';

 const pay=<>{session.capabilities.write&&d.actions.pay.allowed&&<a className="btn btn-primary" href={'/pembelian/tagihan/'+id+'/bayar'}>Catat pembayaran</a>}{session.capabilities.write&&d.actions.pay.allowed&&supplierMoney()&&<Link className="btn btn-outline-secondary" to={'/uangsupplier/baru/batch_payment?'+new URLSearchParams({supplier:s.supplier.value,invoice:id!,nomor:s.number,from:'/pembelian/penyelesaian/dokumen/'+id})}>Bayar bersama tagihan lain</Link>}</>;
 const facts=<section className="receiving-section"><dl className="receiving-facts"><div><dt>{invoice?'Tanggal faktur':s.kind==='return'?'Tanggal dikembalikan':'Tanggal diterima'}</dt><dd>{date(s.date)}</dd></div><div><dt>{invoice?'Penerimaan':s.kind==='return'?'Tagihan asal':'Retur asal'}</dt><dd><SourceDocument226 source={source}/></dd></div><>{source.warehouse&&<div><dt>Gudang</dt><dd>{source.warehouse.label}</dd></div>}</>{record.input.kind==='invoice'&&<><div><dt>Nomor faktur pemasok</dt><dd>{record.input.vendor_number}</dd></div><div><dt>Jatuh tempo</dt><dd>{record.input.due_on?date(record.input.due_on):'Belum ditentukan'}</dd></div></>}<div><dt>Referensi</dt><dd>{record.input.reference||'—'}</dd></div></dl>
   {record.input.kind!=='refund'&&<div className="receiving-items">{record.input.items.map(i=>{const item=source.items.find(x=>x.order_item_id===i.order_item_id);return <div key={i.order_item_id}><strong>{item?.label??'Barang sumber'}</strong><span>{amount(i.quantity)} {item?.unit}{billed(item,i.quantity)}</span></div>;})}</div>}
   <div className="receiving-actions">{documentAction('update','Ubah','ubah')}{documentAction('delete','Hapus','hapus')}{documentAction('duplicate','Duplikat','duplikat')}{write&&d.actions.create_return.allowed&&<Link className="btn btn-outline-secondary" to={'/baru/return/'+id} state={{returnTo:'/dokumen/'+id,parent:location.state??undefined}}>Catat retur</Link>}</div>
   {invoice&&active&&d.actions.create_return.allowed&&s.remaining_minor!=='0'&&<p className="muted">Retur tidak otomatis mengurangi utang ini.</p>}
   {[...held].map(([reason,labels])=><p key={reason} className="receiving-hold">{labels.join(' dan ')} tidak tersedia: {reason}</p>)}
  </section>;
 const money=<section className="receiving-section"><h3>{s.kind==='invoice'?'Pembayaran':s.kind==='return'?'Kredit pemasok':'Uang diterima'}</h3>{s.kind==='return'&&<dl className="receiving-facts"><div><dt>Nilai retur</dt><dd>{rupiah(s.total_minor)}</dd></div>{active&&<><div><dt>Sudah diterima</dt><dd>{rupiah(String(BigInt(s.total_minor)-BigInt(s.remaining_minor)))}</dd></div><div><dt>Sisa kredit</dt><dd><strong>{rupiah(s.remaining_minor)}</strong></dd></div></>}</dl>}{s.kind==='refund'&&<p><strong>{rupiah(s.total_minor)}</strong></p>}{s.kind==='return'&&active&&s.remaining_minor!=='0'&&<p className="muted">Catat refund hanya ketika uang benar-benar diterima.</p>}
   {invoice&&<InvoicePayments session={session} id={id!} active={active} actions={pay} fallback={<dl className="receiving-facts"><div><dt>Nilai tagihan</dt><dd>{rupiah(s.total_minor)}</dd></div><div><dt>Sisa utang</dt><dd><strong>{rupiah(s.remaining_minor)}</strong></dd></div></dl>}/>}
   {invoice&&active&&s.remaining_minor==='0'&&<p className="receiving-note"><strong>Lunas.</strong> Tidak ada sisa utang.</p>}
   {!invoice&&<div className="receiving-actions">{session.capabilities.write&&d.actions.refund.allowed&&<Link className="btn btn-primary" to={'/baru/refund/'+id} state={{returnTo:'/dokumen/'+id,parent:location.state??undefined}}>Terima refund</Link>}{s.kind==='return'&&active&&s.remaining_minor!==s.total_minor&&<Link className="btn btn-outline-secondary" to={'/refund?'+new URLSearchParams({q:s.supplier.label})}>Lihat refund pemasok ini</Link>}</div>}
  </section>;
 // A bill answers what is still owed first; the other documents start with their goods.
 return <>{query.isError&&<State error={query.error} retry={()=>void query.refetch()}/>}<div className="receiving-heading"><div><span className="eyebrow">{labels[s.kind]} · {s.number}</span><h2>{s.supplier.label}</h2><span className="receiving-badge">{status(s)}</span></div><Back to={parentPath(location,routes[s.kind])}/></div>
  {invoice?<>{money}{facts}</>:<>{facts}{money}</>}{s.kind==='invoice'&&<PaymentHistory session={session} id={id!} onAccessLost={onAccessLost}/>}<History session={session} id={id!} onAccessLost={onAccessLost}/>
 </>;
}
function Workspace({session}:{session:Session}){
 const location=useLocation(),navigate=useNavigate();const[uncertain,setUncertain]=useState(()=>pending(session));const[lost,setLost]=useState(false);
 // Generic route focus precedes the list return frame; it must not race it.
 const previous=useRef(location.pathname);useLayoutEffect(()=>{if(previous.current!==location.pathname){previous.current=location.pathname;document.querySelector<HTMLElement>('#main-content')?.focus({preventScroll:true});}},[location.pathname]);
 const onAccessLost=()=>setLost(true);const onUncertain=()=>setUncertain(pending(session)??missingRecovery());
 // Subscribe only to the existing exact detail query; this observer never fetches.
 const documentId=/^\/dokumen\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})(?:\/(?:ubah|hapus|duplikat))?$/.exec(location.pathname)?.[1];
 const evidence=usePurchaseDocumentEvidence(session,documentId,['purchasing',...scope(session),'document',documentId]);
 const known=useKnownKind(session,location.pathname,evidence?.kind);
 const fallback=purchaseParent(location.pathname,evidence?.kind??known);
 const origin=location.state?.returnTo;
 // Only the list Laporan opened returns there; deeper pages keep their own parent.
 const report=useRef(reportEntry(document.referrer,window.location.origin,location.pathname));
 if(!keepsReport(location.pathname))report.current=undefined;
 const payment=usePaymentSources(session,location.pathname);
 // One payment settles one bill, which is also where its own Kembali and Batal lead.
 const bill=payment?.summary.kind==='single_payment'?payment.sources[0]?.source_path:undefined;
 const moneyReturn=location.pathname.startsWith('/uangsupplier/')?sourceReturn(origin??new URLSearchParams(location.search).get('from'),bill??fallback.replace('/pembelian/penyelesaian','')):undefined;
 // An advance or allocation opened from a bill returns to that bill; its form returns to the document first.
 const moneyFrom=location.pathname.startsWith('/dp/dokumen/')?new URLSearchParams(location.search).get('from'):null;
 const advanceBack=/\/(?:ubah|hapus)$/.test(location.pathname)?withOrigin(fallback,moneyFrom):originHref(moneyFrom)??undefined;
 const back=(report.current?.list===location.pathname?report.current.href:undefined)??returnOrigin(location.pathname,location.search)??(moneyFrom&&advanceBack?advanceBack:moneyReturn?(moneyReturn.outsideWorkspace?moneyReturn.path:'/pembelian/penyelesaian'+moneyReturn.path):!mode.test(location.pathname)&&parentPath(location,'')?'/pembelian/penyelesaian'+parentPath(location,''):fallback);
 // Within this workspace the header's Kembali keeps the parent's own list and filter.
 useEffect(()=>{
  const link=document.getElementById('page-back');if(!link)return;
  const click=(e:MouseEvent)=>{
   if(e.defaultPrevented||e.button||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||!/^\/(?:refund$|(?:sumber|dokumen|baru\/(?:invoice|return|refund))\/)/.test(location.pathname))return;
   const to=link.getAttribute('href')??'',root='/pembelian/penyelesaian/';if(!to.startsWith(root))return;
   e.preventDefault();navigate(to.slice(root.length-1),{state:mode.test(location.pathname)?location.state:parentState(location.state)});
  };
  link.addEventListener('click',click);return()=>link.removeEventListener('click',click);
 });
 usePurchaseNavigation({family:'purchasing',pathname:location.pathname,identity:session,evidence,back,asset:assetStage(location.pathname,returnOrigin(location.pathname,location.search)??moneyReturn?.path,payment),blocked:lost||!!uncertain});
 return <>
  {lost?<State error={new Error('Akses atau perusahaan berubah. Buka kembali halaman pada perusahaan yang benar.')}/>:uncertain?<Recovery session={session} value={uncertain} onAccessLost={onAccessLost} resolved={ack=>{setUncertain(null);refreshApplied(session,ack.document_id);navigate('/dokumen/'+ack.document_id,{replace:true});}}/>:<Routes>
   <Route path="/" element={<List session={session} kind="invoice" onAccessLost={onAccessLost}/>}/>{(['invoice','return','refund']as const).map(kind=><Route key={kind} path={routes[kind]} element={<List session={session} kind={kind} onAccessLost={onAccessLost}/>}/>)}
   <Route path="/baru/asset_receipt/:sourceId" element={<AssetReceiptForm key={location.pathname} session={session} onAccessLost={onAccessLost}/>}/><Route path="/uangsupplier/*" element={<SupplierMoneyApplication parent={session}/>}/><Route path="/dp/*" element={<AdvancesApplication parent={session}/>}/><Route path="/sumber/:kind" element={<Sources session={session} onAccessLost={onAccessLost}/>}/><Route path="/baru/:kind/:sourceId" element={<Editor key={location.pathname} session={session} onUncertain={onUncertain} onAccessLost={onAccessLost}/>}/><Route path="/dokumen/:id/:mode" element={<Editor key={location.pathname} session={session} onUncertain={onUncertain} onAccessLost={onAccessLost}/>}/><Route path="/dokumen/:id" element={<Detail session={session} onAccessLost={onAccessLost}/>}/><Route path="*" element={<><State error={new Error('Halaman tidak ditemukan.')}/><Back/></>}/>
  </Routes>}
 </>;
}
export function PurchasingApplication(){
 const bootstrap=useQuery({queryKey:['purchasing-bootstrap'],queryFn:({signal})=>call<Session>('/bootstrap',null,signal)});const first=useRef<Session|null>(null);if(bootstrap.data&&!first.current)first.current=bootstrap.data;
 usePurchaseShellGuard(accessChanged(bootstrap.error)||!!first.current&&!!bootstrap.data&&(bootstrap.data.actor_id!==first.current.actor_id||bootstrap.data.company_id!==first.current.company_id));
 if(!first.current)return <div className="receiving-app"><State error={bootstrap.error} retry={()=>void bootstrap.refetch()}/></div>;
 const session=bootstrap.data??first.current;if(session.actor_id!==first.current.actor_id||session.company_id!==first.current.company_id||accessChanged(bootstrap.error))return <div className="receiving-app"><State error={new Error('Sesi atau perusahaan berubah. Muat ulang halaman untuk melanjutkan.')}/><button onClick={()=>location.reload()}>Muat ulang</button></div>;
 return <div className="receiving-app"><Workspace key={scope(session).join(':')} session={session}/></div>;
}
export function PurchasingRoot(){const router=useWorkspaceRouter(<PurchasingApplication/>,'/pembelian/penyelesaian');return <QueryClientProvider client={client}><RouterProvider router={router}/></QueryClientProvider>;}
