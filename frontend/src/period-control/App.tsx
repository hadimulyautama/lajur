import {PageTitle} from '../components/PageTitle';
import {useEffect,useRef,useState} from 'react';
import {useQuery,useInfiniteQuery,useMutation,useQueryClient} from '@tanstack/react-query';
import {useSearchParams} from 'react-router-dom';
import {useForm} from 'react-hook-form';
import {Alert,Button,Form} from 'react-bootstrap';
import {LoadingStatus} from '../components/LoadingStatus';
import {useMobileList,useAppendObserver} from '../components/PagedTransactions';
import {accessChanged,date} from '../receiving/api';
import {call,pending,remember,forget,knownRollback,verifiedAck,type Schema,type Command,type Session,type InvalidPending} from './api';
import '../closing-preview/closing-preview.scss';
import './period-control.scss';
export function PeriodControlApp({expectedCompany}:{expectedCompany:string}){
 const boot=useQuery({queryKey:['period-control-bootstrap',expectedCompany],queryFn:({signal})=>call<Session>('/bootstrap',null,signal),retry:false});
 if(boot.error)return <Alert variant="warning" role="alert">{boot.error.message}<Button onClick={()=>void boot.refetch()}>Coba lagi</Button></Alert>;
 if(!boot.data)return <LoadingStatus/>;
 if(boot.data.company_id!==expectedCompany)return <Alert variant="warning" role="alert">Perusahaan berubah. Buka kembali halaman.</Alert>;
 return <PeriodWorkspace key={boot.data.actor_id+'/'+boot.data.company_id} session={boot.data}/>;
}
export function PeriodWorkspace({session}:{session:Session}){
 const[params,setParams]=useSearchParams(),mobile=useMobileList(),client=useQueryClient();
 const page=Math.max(1,Number(params.get('control_page')??1)||1),size=[10,20,50,100].includes(Number(params.get('control_size')??20))?Number(params.get('control_size')??20):20,selected=params.get('period_id');
 const[lost,setLost]=useState(false),[epoch,setEpoch]=useState(0);
 const key=['period-control',session.actor_id,session.company_id];
 const list=useInfiniteQuery({queryKey:[...key,'list',size,mobile?'append':page,epoch],initialPageParam:mobile?1:page,queryFn:async({pageParam,signal})=>{
  const d=await call<Schema['PeriodPage']>('/periods?'+new URLSearchParams({page:String(pageParam),per_page:String(size)}),session,signal);
  if(d.rows.some(r=>r.company_id!==session.company_id))throw new Error('Perusahaan pada respons tidak cocok.');return d;
 },getNextPageParam:d=>d.page*d.per_page<d.total?d.page+1:undefined,retry:false});
 useEffect(()=>{if(accessChanged(list.error)){setLost(true);void client.cancelQueries({queryKey:key});}},[list.error]);
 const rows=[...new Map((list.data?.pages??[]).flatMap(p=>p.rows).map(r=>[r.period_id,r])).values()],total=list.data?.pages[0]?.total??0;
 const saved=pending(session);
 const next=()=>void list.fetchNextPage({cancelRefetch:false});const sentinel=useAppendObserver(mobile,!!list.hasNextPage,list.isFetching,list.isError,next);
 const change=(values:Record<string,string>)=>{const p=new URLSearchParams(params);for(const[k,v]of Object.entries(values))p.set(k,v);setParams(p);};
 if(lost)return <Alert variant="warning" role="alert">Sesi atau perusahaan berubah. Buka kembali halaman.</Alert>;
 return <section className="closing-preview period-control">
  <header><PageTitle>Tutup Buku</PageTitle><p>Kunci atau buka kembali periode dengan alasan dan riwayat. Tindakan ini tidak membuat jurnal penutup atau memindahkan laba.</p></header>
  {saved&&!('invalid'in saved)&&selected!==saved.period_id&&<Alert variant="warning" role="alert">Ada permintaan periode yang belum selesai diperiksa. <Button onClick={()=>change({period_id:saved.period_id})}>Buka periode permintaan</Button></Alert>}
  <Form.Group className="closing-filters"><Form.Label htmlFor="period-list-size">Tampilkan</Form.Label><Form.Select id="period-list-size" value={size} onChange={e=>change({control_size:e.target.value,control_page:'1'})}>{[10,20,50,100].map(n=><option key={n} value={n}>{n}</option>)}</Form.Select></Form.Group>
  {list.error&&<Alert variant="warning" role="alert">{list.error.message}<Button onClick={()=>setEpoch(x=>x+1)}>Coba lagi</Button></Alert>}
  {!list.data&&!list.error&&<LoadingStatus/>}
  {list.data&&<><p>{total} periode · Asia/Jakarta</p>{total===0?<p>Belum ada periode buku.</p>:<ol className="period-cards">{rows.map(r=><li key={r.period_id}><Button variant={selected===r.period_id?'primary':'outline-secondary'} aria-current={selected===r.period_id?'true':undefined} onClick={()=>change({period_id:r.period_id})}><strong>{date(r.start)}–{date(r.end)}</strong><span>{r.open?'Terbuka':'Terkunci'}</span><small>Revisi {r.revision}</small></Button></li>)}</ol>}
  <div ref={sentinel} aria-hidden="true"/><nav aria-label="Halaman periode">{mobile?(list.hasNextPage&&<Button disabled={list.isFetching} onClick={next}>Muat berikutnya</Button>):<><Button disabled={page===1||list.isFetching} onClick={()=>change({control_page:String(page-1)})}>Sebelumnya</Button><span> Halaman {page} </span><Button disabled={page*size>=total||list.isFetching} onClick={()=>change({control_page:String(page+1)})}>Berikutnya</Button></>}</nav></>}
  {selected&&<PeriodDetail key={session.actor_id+'/'+session.company_id+'/'+selected} session={session} periodId={selected}/>}
 </section>;
}
function PeriodDetail({session,periodId}:{session:Session;periodId:string}){
 const client=useQueryClient(),base=['period-control',session.actor_id,session.company_id],mobile=useMobileList();
 const[historyPage,setHistoryPage]=useState(1),[historySize,setHistorySize]=useState(20);
 const[recovery,setRecovery]=useState<Command|InvalidPending|null>(()=>pending(session)),[knownRejected,setKnownRejected]=useState(false),[notice,setNotice]=useState(''),[lost,setLost]=useState(false);
 const form=useForm<{reason:string}>({defaultValues:{reason:''}}),flight=useRef(false);
 const state=useQuery({queryKey:[...base,'state',periodId],queryFn:async({signal})=>{const s=await call<Schema['PeriodState']>('/periods/'+periodId,session,signal);if(s.company_id!==session.company_id||s.period_id!==periodId)throw new Error('Perusahaan atau periode berubah.');return s;},retry:false});
 const preview=useQuery({queryKey:[...base,'preview',periodId,state.data?.revision],enabled:!!state.data&&state.data.start<=session.today,queryFn:async({signal})=>{const d=await call<Schema['Readiness']>('/periods/'+periodId+'/preview',session,signal);if(d.current.company_id!==session.company_id||d.current.period_id!==periodId||d.snapshot.company_id!==session.company_id)throw new Error('Perusahaan atau periode berubah.');return d;},retry:false});
 const history=useInfiniteQuery({queryKey:[...base,'history',periodId,state.data?.revision,historySize,mobile?'append':historyPage],initialPageParam:mobile?1:historyPage,queryFn:async({pageParam,signal})=>{
  const d=await call<Schema['HistoryPage']>('/periods/'+periodId+'/history?'+new URLSearchParams({per_page:String(historySize),page:String(pageParam)}),session,signal);
  if(d.rows.some(r=>r.period_id!==periodId))throw new Error('Riwayat tidak cocok dengan periode.');return d;
 },getNextPageParam:d=>d.page*d.per_page<d.total?d.page+1:undefined,retry:false});
 const historyRows=[...new Map((history.data?.pages??[]).flatMap(p=>p.rows).map(r=>[r.event_id,r])).values()],historyTotal=history.data?.pages[0]?.total??0;
 const historyChanged=history.data?.pages.some(p=>p.total!==historyTotal)??false;
 const moreHistory=()=>void history.fetchNextPage({cancelRefetch:false});
 const historySentinel=useAppendObserver(mobile,!!history.hasNextPage,history.isFetching,history.isError||historyChanged,moreHistory);
 const mutation=useMutation({mutationFn:async(c:Command)=>{
  const a=await call<Schema['Applied']>('/commands',session,undefined,c,true);if(!verifiedAck(a,c,session))throw new Error('Hasil belum dapat diverifikasi. Periksa permintaan yang sama.');return a;
 },onSettled:()=>{flight.current=false;},onSuccess:(a)=>{const clean=forget(session);setRecovery(clean?null:pending(session));setKnownRejected(false);setNotice(a.replayed?'Hasil permintaan yang sama sudah dikonfirmasi.':a.receipt.kind==='close'?'Periode berhasil dikunci.':'Periode berhasil dibuka kembali.');client.setQueryData([...base,'state',periodId],a.current);void client.invalidateQueries({queryKey:base});form.reset();},onError:(error,c)=>{setKnownRejected(knownRollback(error,c));if(accessChanged(error))setLost(true);}});
 useEffect(()=>{if([state.error,preview.error,history.error].some(accessChanged)){setLost(true);void client.cancelQueries({queryKey:base});}},[state.error,preview.error,history.error]);
 const send=(c:Command)=>{if(flight.current)return;flight.current=true;setNotice('');setKnownRejected(false);mutation.mutate(c);};
 const submit=form.handleSubmit(v=>{
  if(!state.data||recovery||pending(session)||flight.current||mutation.isPending||!session.capabilities.write||lost)return;
  const s=state.data,c:Command={company_id:session.company_id,period_id:periodId,request_id:crypto.randomUUID(),action:s.open?'close':'reopen',expected_revision:s.revision,reason:v.reason.trim(),...(s.open?{}:{closed_event_id:s.closed_event_id})};
  try{remember(session,c);setRecovery(c);send(c);}catch(error){setNotice(error instanceof Error?error.message:'Pemulihan belum tersedia; tidak ada pengiriman.');}
 });
 const discardRejected=()=>{if(knownRejected&&forget(session)){setRecovery(null);setKnownRejected(false);mutation.reset();void client.invalidateQueries({queryKey:base});}};
 if(lost)return <Alert variant="warning" role="alert">Sesi atau perusahaan berubah. Catatan permintaan tetap tersimpan; tidak ada pengiriman baru.</Alert>;
 if(state.error)return <Alert variant="warning" role="alert">{state.error.message}<Button onClick={()=>void state.refetch()}>Coba lagi</Button></Alert>;
 if(!state.data)return <LoadingStatus/>;
 const s=state.data;
 return <section className="period-detail" aria-label="Detail periode" aria-busy={mutation.isPending}>
  <h2>{date(s.start)}–{date(s.end)} · {s.open?'Terbuka':'Terkunci'}</h2>
  {notice&&<Alert variant="info" role="status">{notice}</Alert>}
  {mutation.error&&<Alert variant="warning" role="alert">{mutation.error.message}</Alert>}
  {recovery&&<Alert variant="warning" role="alert">{'invalid'in recovery?recovery.message:<>Permintaan {recovery.request_id} masih disimpan. {'period_id'in recovery&&recovery.period_id!==periodId?'Buka periode asal untuk memeriksanya.':<Button disabled={mutation.isPending||!session.capabilities.write} onClick={()=>send(recovery)}>Periksa permintaan yang sama</Button>}</>}{knownRejected&&<Button disabled={mutation.isPending} onClick={discardRejected}>Perbarui isian setelah penolakan server</Button>}</Alert>}
  {preview.error&&<Alert variant="warning" role="alert">{preview.error.message}<Button onClick={()=>void preview.refetch()}>Coba lagi</Button></Alert>}
  {preview.data&&<section aria-label="Kesiapan periode"><p>{preview.data.snapshot.total_outstanding} kewajiban belum selesai · {preview.data.snapshot.inactive_plan_count} jadwal nonaktif untuk ditinjau.</p><ul>{preview.data.snapshot.outstanding.map(r=><li key={[r.module,r.document_id,r.version,r.ordinal].join('/')}><strong>{r.label}</strong> · {date(r.book_date)}<p>{r.reason||'Belum ada hasil kanonis yang sah.'}</p></li>)}</ul><p>Server memeriksa ulang jurnal, sumber dan kewajiban setelah mengambil kunci. Angka nol bukan jaminan penguncian akan diterima.</p></section>}
  {s.start>session.today&&<p>Periode belum dimulai.</p>}
  <Form onSubmit={submit}><Form.Group><Form.Label htmlFor="period-reason">Alasan {s.open?'penguncian':'buka kembali'}</Form.Label><Form.Control as="textarea" id="period-reason" rows={3} maxLength={1000} disabled={!!recovery||mutation.isPending||!session.capabilities.write} {...form.register('reason',{required:'Isi alasan.',validate:v=>v.trim().length>0||'Isi alasan.'})}/>{form.formState.errors.reason&&<p role="alert">{form.formState.errors.reason.message}</p>}</Form.Group><Button type="submit" disabled={!!recovery||mutation.isPending||!session.capabilities.write||s.open&&(s.end>=session.today||!preview.data||!!preview.error)}>{s.open?'Kunci periode':'Buka kembali periode'}</Button>{!session.capabilities.write&&<p>Akses saat ini hanya untuk membaca.</p>}</Form>
  <h3>Riwayat</h3><Form.Group><Form.Label htmlFor="period-history-size">Tampilkan riwayat</Form.Label><Form.Select id="period-history-size" value={historySize} onChange={e=>{setHistorySize(Number(e.target.value));setHistoryPage(1);}}>{[10,20,50,100].map(n=><option key={n} value={n}>{n}</option>)}</Form.Select></Form.Group>
  {history.error?<Alert variant="warning" role="alert">{history.error.message}<Button onClick={()=>void history.refetch()}>Coba lagi</Button></Alert>:history.data?<><ol>{historyRows.map(e=><li key={e.event_id}><strong>{e.kind==='baseline'?'Status awal yang diamati':e.kind==='close'?'Dikunci':'Dibuka kembali'}</strong> · Revisi {e.revision}<p>{e.reason}</p><small>Pelaku {e.observed_actor_id} · {e.recorded_at}</small></li>)}</ol>
  {historyChanged&&<Alert variant="warning" role="alert">Riwayat berubah. <Button onClick={()=>{setHistoryPage(1);void client.resetQueries({queryKey:[...base,'history',periodId]});}}>Muat riwayat terbaru</Button></Alert>}
  <div ref={historySentinel} aria-hidden="true"/><nav aria-label="Halaman riwayat periode">{mobile?(history.hasNextPage&&<Button disabled={history.isFetching||historyChanged} onClick={moreHistory}>Muat riwayat berikutnya</Button>):<><Button disabled={historyPage===1||history.isFetching} onClick={()=>setHistoryPage(p=>p-1)}>Riwayat sebelumnya</Button><span> Halaman {historyPage} · {historyTotal} riwayat </span><Button disabled={historyPage*historySize>=historyTotal||history.isFetching} onClick={()=>setHistoryPage(p=>p+1)}>Riwayat berikutnya</Button></>}</nav></>:<LoadingStatus/>}
 </section>;
}
