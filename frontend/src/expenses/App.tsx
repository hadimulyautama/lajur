import {useLayoutEffect,useRef,useState,type ReactNode} from 'react';
import {QueryClient,QueryClientProvider,useQuery} from '@tanstack/react-query';
import {RouterProvider,useLocation,useNavigate,useSearchParams} from 'react-router-dom';
import {LoadingStatus} from '../components/LoadingStatus';
import {PagedTransactions,type Column} from '../components/PagedTransactions';
import {accessChanged,date,rupiah,scope,type Session} from '../receiving/api';
import {useWorkspaceRouter} from '../purchasing/workspace-router';
import {call,EXPENSE,KIND,nextRun,ORDER,prepaidStatus,runReason,SCHEDULE,workerWarning,type Schema} from './api';
import '../receiving/receiving.scss';

const client=new QueryClient({defaultOptions:{queries:{retry:false,staleTime:0,gcTime:300000,refetchOnWindowFocus:true}}});
const TITLES:Record<string,string>={'/biaya':'Biaya','/biaya/berulang':'Biaya Berulang','/biaya-dibayar-di-muka':'Biaya Dibayar di Muka'};
const clean=(pathname:string)=>pathname.replace(/\/$/,'');
type ListProps={session:Session;onLost:()=>void};
const Changed=()=><div role="alert" className="receiving-error">Sesi atau perusahaan berubah. Muat ulang halaman untuk melanjutkan.<button type="button" className="btn btn-outline-secondary" onClick={()=>window.location.reload()}>Muat ulang</button></div>;
const Cell=({main,note}:{main:ReactNode;note?:ReactNode})=><>{main}{note&&<small>{note}</small>}</>;
const labelOf=<K extends string>(labels:Record<K,string>,value:string|null):K|'semua'=>value&&Object.hasOwn(labels,value)?value as K:'semua';

function useFilter(){
 const[params,setParams]=useSearchParams();
 const set=(name:string,value:string)=>{const next=new URLSearchParams(params);if(value)next.set(name,value);else next.delete(name);next.delete('page');setParams(next);};
 return{params,setParams,set};
}
function Select({label,value,options,empty,onChange}:{label:string;value:string;options:readonly (readonly [string,string])[];empty?:string;onChange:(value:string)=>void}){
 return <label>{label}<select value={value} onChange={e=>onChange(e.target.value)}>{empty&&<option value="">{empty}</option>}{options.map(([key,text])=><option key={key} value={key}>{text}</option>)}</select></label>;
}

const EXPENSE_COLUMNS:Column<Schema['Expense']>[]=[
 {label:'Nomor',cell:r=><Cell main={<strong>{r.number}</strong>} note={r.item_count+' item · '+KIND[r.recurring?'berulang':'sekali']}/>},
 {label:'Tanggal',cell:r=>date(r.date)},
 {label:'Penerima',cell:r=>r.payees||'—'},
 {label:'Referensi',cell:r=>r.reference||'—'},
 {label:'Jumlah',amount:true,cell:r=>r.status==='draf'?'—':rupiah(r.total_minor)},
 {label:'Dibayar',amount:true,cell:r=>r.status==='draf'?'—':rupiah(r.paid_minor)},
 {label:'Sisa',amount:true,cell:r=>r.status==='draf'?'—':rupiah(r.remaining_minor)},
 {label:'Status',cell:r=>EXPENSE[r.status]},
];
function Expenses({session,onLost}:ListProps){
 const{params,setParams,set}=useFilter();
 const status=labelOf(EXPENSE,params.get('status')),kind=labelOf(KIND,params.get('jenis'));
 const wanted=params.get('urut'),order=wanted&&Object.hasOwn(ORDER,wanted)?wanted:'tanggal_desc';
 const from=params.get('mulai')??'',to=params.get('sampai')??'',payee=params.get('penerima')??'';
 const active=[from,to,payee,order!=='tanggal_desc'].filter(Boolean).length;
 const[open,setOpen]=useState(active>0);
 const payees=useQuery<Schema['Payees']>({queryKey:['expense-payees',...scope(session),payee],enabled:open,placeholderData:previous=>previous,queryFn:({signal})=>call<Schema['Payees']>('/payees'+(payee?'?selected='+encodeURIComponent(payee):''),session,signal)});
 const filtered=!!(params.get('q')||status!=='semua'||kind!=='semua'||active);
 return <><PagedTransactions<Schema['Expense']> key="biaya" identity={[...scope(session),'expenses',status,kind,order,from,to,payee]} title="Biaya" titleRole="page" description="Catat dan pantau pengeluaran perusahaan." searchLabel="Cari nomor, referensi atau penerima" unit="biaya"
  action={<a className="btn btn-primary" href="/biaya/dokumen/baru">Tambah Biaya</a>}
  filters={<>
   <Select label="Jenis biaya" value={kind} options={[['semua','Semua biaya'],...Object.entries(KIND)]} onChange={value=>set('jenis',value==='semua'?'':value)}/>
   <Select label="Status pembayaran" value={status} options={[['semua','Semua status'],...Object.entries(EXPENSE)]} onChange={value=>set('status',value==='semua'?'':value)}/>
   <details className="transaction-more-filters" open={open} onToggle={e=>setOpen(e.currentTarget.open)}><summary>Filter lainnya{active>0&&' ('+active+')'}</summary><div className="transaction-filters">
    <label>Dari tanggal<input type="date" value={from} max={to||undefined} onChange={e=>set('mulai',e.target.value)}/></label>
    <label>Sampai tanggal<input type="date" value={to} min={from||undefined} onChange={e=>set('sampai',e.target.value)}/></label>
    <Select label="Penerima" value={payee} empty="Semua penerima" options={(payees.data?.items??[]).map(c=>[c.value,c.label] as const)} onChange={value=>set('penerima',value)}/>
    <Select label="Urutkan" value={order} options={Object.entries(ORDER)} onChange={value=>set('urut',value==='tanggal_desc'?'':value)}/>
   </div>{payees.isError&&<p role="alert">Pilihan penerima belum dapat dimuat. <button type="button" className="btn btn-outline-secondary" onClick={()=>void payees.refetch()}>Coba lagi</button></p>}</details>
   {filtered&&<button type="button" className="btn btn-outline-secondary" onClick={()=>{const size=params.get('per_page');setParams(size?{per_page:size}:{});}}>Reset filter</button>}
  </>}
  empty="Tidak ada biaya yang sesuai filter." onAccessLost={onLost} columns={EXPENSE_COLUMNS} monthly={order.startsWith('tanggal_')}
  load={(q,page,size,signal)=>{
   const query=new URLSearchParams({q,status,kind,order,page:String(page),per_page:String(size)});
   for(const[name,value]of[['from',from],['to',to],['payee',payee]] as const)if(value)query.set(name,value);
   return call<Schema['ExpensePage']>('/documents?'+query,session,signal);
  }}
  row={r=>({id:r.id,date:r.date,name:r.payees||'—',number:r.number,amount:r.total_minor,amountText:r.status==='draf'?'Belum diposting':undefined,status:EXPENSE[r.status],hint:KIND[r.recurring?'berulang':'sekali']+' · '+r.item_count+' item'+(r.status!=='draf'&&!r.remaining_minor.startsWith('-')&&r.remaining_minor!=='0'?' · Sisa '+rupiah(r.remaining_minor):''),href:'/biaya/dokumen/'+r.id})}/>
  <details className="receiving-section"><summary>Riwayat</summary><p className="receiving-actions"><a className="btn btn-outline-secondary" href="/biaya/riwayat-dihapus">Riwayat dihapus</a><a className="btn btn-outline-secondary" href="/biaya-terutang">Biaya format sebelumnya</a></p></details></>;
}

const interval=(r:Schema['Schedule'])=>r.interval_months+' bulan';
const scheduleAmount=(r:Schema['Schedule'])=>r.amount_minor===null?'Nilai perlu diperiksa':rupiah(r.amount_minor);
const SCHEDULE_COLUMNS:Column<Schema['Schedule']>[]=[
 {label:'Nomor jadwal / keterangan',cell:r=><Cell main={<strong>{r.number}</strong>} note={r.reference||'—'}/>},
 {label:'Nominal isian per kejadian',amount:true,cell:scheduleAmount},
 {label:'Ulang setiap',cell:interval},
 {label:'Pelaksanaan berikutnya',cell:r=>{const next=nextRun(r);return <Cell main={next.text} note={next.note}/>;}},
 {label:'Pelaksanaan terakhir',cell:({last_run:run})=>!run?'Belum ada pelaksanaan':<Cell main={run.succeeded?'Biaya terbentuk':'Belum berhasil'} note={<>{date(run.date)}{run.document&&<> · <a href={'/biaya/dokumen/'+run.document.value}>{run.document.label}</a></>}{!run.succeeded&&<> · {runReason(run.reason)}</>}</>}/>},
 {label:'Status jadwal',cell:r=><Cell main={SCHEDULE[r.status]} note={workerWarning(r)}/>},
];
function Schedules({session,onLost}:ListProps){
 const{params,set}=useFilter();const status=labelOf(SCHEDULE,params.get('status'));
 return <><PagedTransactions<Schema['Schedule']> key="berulang" identity={[...scope(session),'expense-schedules',status]} title="Biaya Berulang" titleRole="page" description="Jadwalkan pembentukan transaksi biaya dan periksa hasil pelaksanaannya." searchLabel="Cari nomor atau keterangan jadwal" unit="jadwal"
  action={<a className="btn btn-primary" aria-label="Tambah Biaya Berulang" href="/biaya/berulang/baru">Tambah Biaya</a>}
  filters={<Select label="Status jadwal" value={status} options={[['semua','Semua status'],...Object.entries(SCHEDULE)]} onChange={value=>set('status',value==='semua'?'':value)}/>}
  empty={params.get('q')||status!=='semua'?'Tidak ada jadwal yang sesuai filter.':'Belum ada jadwal Biaya Berulang.'} onAccessLost={onLost} columns={SCHEDULE_COLUMNS} monthly={false}
  load={(q,page,size,signal)=>call<Schema['SchedulePage']>('/schedules?'+new URLSearchParams({q,status,page:String(page),per_page:String(size)}),session,signal)}
  row={r=>{const next=nextRun(r),warning=workerWarning(r);return{id:r.id,date:'',name:r.reference||'Biaya Berulang',number:r.number,amount:r.amount_minor??'0',amountText:scheduleAmount(r),status:SCHEDULE[r.status],hint:'Setiap '+interval(r)+' · Berikutnya: '+next.text+(r.last_run?' · Terakhir: '+date(r.last_run.date):'')+(warning?' · '+warning:''),href:'/biaya/berulang/'+r.id};}}/>
  <p className="receiving-section"><strong>Bayar Nanti.</strong> Jadwal membentuk Biaya terutang. Pembayaran dicatat terpisah pada Biaya yang terbentuk. Aturan PPN ada pada setiap item; versi pajak mengikuti tanggal kejadian terjadwal. Nominal isian belum tentu total utang bila harga belum termasuk PPN. Aktif menunjukkan status jadwal, bukan jaminan pelaksana sedang sehat. Semua Biaya hasil tetap ada dalam daftar Biaya.</p></>;
}

const nextRecognition=(r:Schema['Prepaid'])=>r.next_date?date(r.next_date):'Tidak ada';
const PREPAID_COLUMNS:Column<Schema['Prepaid']>[]=[
 {label:'Nomor / referensi',cell:r=><Cell main={<strong>{r.number}</strong>} note={r.reference}/>},
 {label:'Tanggal bayar',cell:r=>date(r.date)},
 {label:'Nilai pencatatan neto',amount:true,cell:r=>rupiah(r.amount_minor)},
 {label:'Diakui',amount:true,cell:r=>rupiah(r.recognized_minor)},
 {label:'Sisa dokumen',amount:true,cell:r=>rupiah(r.remaining_minor)},
 {label:'Pengakuan berikut',cell:r=><Cell main={nextRecognition(r)} note={r.overdue?'Belum diproses sejak tanggal ini':undefined}/>},
 {label:'Status',cell:prepaidStatus},
];
function PrepaidList({session,onLost}:ListProps){
 const[params]=useSearchParams();
 return <PagedTransactions<Schema['Prepaid']> key="dimuka" identity={[...scope(session),'expense-prepaid']} title="Biaya Dibayar di Muka" titleRole="page" description="Pembayaran sekali, pengakuan beban bulanan, dan sisa aset per dokumen." searchLabel="Cari nomor atau referensi" unit="dokumen"
  action={<a className="btn btn-primary" aria-label="Tambah Biaya Dibayar di Muka" href="/biaya-dibayar-di-muka/baru">Tambah Biaya</a>}
  empty={params.get('q')?'Tidak ada hasil untuk filter ini.':'Belum ada biaya dibayar di muka. Tambahkan pembayaran pertama untuk membuat jadwal.'} onAccessLost={onLost} columns={PREPAID_COLUMNS} monthly={false}
  load={(q,page,size,signal)=>call<Schema['PrepaidPage']>('/prepaid?'+new URLSearchParams({q,page:String(page),per_page:String(size)}),session,signal)}
  row={r=>({id:r.id,date:r.date,name:r.reference||'Biaya Dibayar di Muka',number:r.number,amount:r.remaining_minor,status:prepaidStatus(r),hint:'Sisa aset dokumen · Nilai neto '+rupiah(r.amount_minor)+' · Diakui '+rupiah(r.recognized_minor)+' · Berikutnya: '+nextRecognition(r)+(r.overdue?' (belum diproses)':''),href:'/biaya-dibayar-di-muka/'+r.id})}/>;
}

/** The server draws the heading and tabs once; a tab only changes what they say. */
function useShell(path:string){
 const navigate=useNavigate();const first=useRef(path);
 useLayoutEffect(()=>{
  const title=TITLES[path]!;
  for(const link of document.querySelectorAll<HTMLAnchorElement>('.biaya-module-nav a')){if(clean(link.pathname)===path)link.setAttribute('aria-current','page');else link.removeAttribute('aria-current');}
  if(first.current!==path){
   first.current='';document.querySelector('[data-expense-notice]')?.remove();
   document.title=title+' · Lajur';
   const heading=document.querySelector('.page-route-label');if(heading)heading.textContent=title;
   document.querySelector<HTMLElement>('.page-location')?.setAttribute('data-navigation-path',path);
   const leaf=document.createElement('li'),label=document.createElement('span');label.setAttribute('aria-current','page');label.textContent=title;leaf.append(label);
   const trail=[leaf];
   if(path!=='/biaya'){const parent=document.createElement('li'),link=document.createElement('a');link.href='/biaya';link.textContent='Biaya';parent.append(link);trail.unshift(parent);}
   document.getElementById('page-breadcrumb')?.replaceChildren(...trail);
  }
 },[path]);
 useLayoutEffect(()=>{
  const nav=document.querySelector<HTMLElement>('.biaya-module-nav');
  const click=(event:MouseEvent)=>{
   if(event.defaultPrevented||event.button||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey||!(event.target instanceof Element))return;
   const link=event.target.closest<HTMLAnchorElement>('a');
   if(!link||link.target||link.origin!==location.origin||!Object.hasOwn(TITLES,clean(link.pathname)))return;
   event.preventDefault();if(link.href!==location.href)void navigate(link.pathname+link.search);
  };
  nav?.addEventListener('click',click);return()=>nav?.removeEventListener('click',click);
 },[navigate]);
}
function Workspace(){
 const path=clean(useLocation().pathname);const[lost,setLost]=useState(false);
 const bootstrap=useQuery({queryKey:['expenses-bootstrap'],queryFn:({signal})=>call<Session>('/bootstrap',null,signal)});
 const first=useRef<Session|null>(null);if(bootstrap.data&&!first.current)first.current=bootstrap.data;
 const session=first.current;
 const changed=lost||accessChanged(bootstrap.error)||!!session&&!!bootstrap.data&&scope(bootstrap.data).join()!==scope(session).join();
 useShell(path);
 const List=path==='/biaya/berulang'?Schedules:path==='/biaya-dibayar-di-muka'?PrepaidList:Expenses;
 return <div className="receiving-app">{changed?<Changed/>:session?<List session={session} onLost={()=>setLost(true)}/>:bootstrap.error?<div role="alert" className="receiving-error">{bootstrap.error.message}<button type="button" className="btn btn-outline-secondary" onClick={()=>void bootstrap.refetch()}>Coba lagi</button></div>:<LoadingStatus/>}</div>;
}
export function ExpensesRoot(){const router=useWorkspaceRouter(<Workspace/>,'/');return <QueryClientProvider client={client}><RouterProvider router={router}/></QueryClientProvider>;}
