import {PageTitle} from '../components/PageTitle';
import {useEffect,useState} from 'react';
import {useInfiniteQuery,useQuery,useQueryClient} from '@tanstack/react-query';
import {useSearchParams} from 'react-router-dom';
import {useForm} from 'react-hook-form';
import {Alert,Button,Form,Nav} from 'react-bootstrap';
import {LoadingStatus} from '../components/LoadingStatus';
import {useMobileList,useAppendObserver} from '../components/PagedTransactions';
import {rupiah} from '../components/money';
import type {components} from '../api/closing-preview.generated';
import '../receiving/receiving.scss';
import './closing-preview.scss';
import {PeriodControlApp} from '../period-control/App';
type Preview=components['schemas']['ClosingPreview'];
type Bootstrap=components['schemas']['ClosingBootstrap'];
const API='/api/v1/accounting/closing-preview';
class AccessError extends Error{}
async function read<T>(path:string,signal:AbortSignal,company?:string):Promise<T>{
 const response=await fetch(API+path,{credentials:'same-origin',cache:'no-store',signal,headers:company?{'X-Lajur-Company':company}:{}});
 if([401,403,409].includes(response.status))throw new AccessError('Sesi atau perusahaan berubah. Buka kembali halaman.');
 if(!response.ok)throw new Error('Pratinjau belum dapat dibaca. Buku tidak berubah.');
 return response.json() as Promise<T>;
}
export const displayedDate=(day:string)=>{const p=day.split('-');return `${p[2]}-${p[1]}-${p[0]}`;};
const labels:Record<string,string>={prepaid41:'Biaya Dibayar di Muka',biaya58:'Biaya Berulang',aset62:'Penyusutan',aset_penyesuaian:'Penyusutan komponen',sumber_perbaikan:'Sumber perbaikan aset'};
const source:Record<string,string>={prepaid41:'/biaya-dibayar-di-muka/',biaya58:'/biaya/berulang/',aset62:'/aset-tetap/'};
export function ClosingApp(){
 const [modeParams,setModeParams]=useSearchParams();
 const bootstrap=useQuery({queryKey:['closing-preview-bootstrap'],queryFn:({signal})=>read<Bootstrap>('/bootstrap',signal),retry:false});
 if(bootstrap.isError)return <Alert variant="warning" role="alert">{bootstrap.error.message}<Button onClick={()=>void bootstrap.refetch()}>Coba lagi</Button></Alert>;
 if(!bootstrap.data)return <><PageTitle>Pratinjau Tutup Buku</PageTitle><LoadingStatus/></>;
 const control=modeParams.get('mode')==='periods';
 return <><Nav variant="tabs" role="tablist" aria-label="Tutup Buku" activeKey={control?'periods':'preview'} onSelect={mode=>{const p=new URLSearchParams(modeParams);p.set('mode',mode==='periods'?'periods':'preview');setModeParams(p);}}><Nav.Item><Nav.Link id="closing-mode-preview" eventKey="preview" role="tab" aria-selected={!control} aria-controls="closing-mode-panel">Pratinjau</Nav.Link></Nav.Item><Nav.Item><Nav.Link id="closing-mode-periods" eventKey="periods" role="tab" aria-selected={control} aria-controls="closing-mode-panel">Kunci dan buka periode</Nav.Link></Nav.Item></Nav><section id="closing-mode-panel" role="tabpanel" aria-labelledby={control?'closing-mode-periods':'closing-mode-preview'}>{control?<PeriodControlApp expectedCompany={bootstrap.data.company_id}/>:<Workspace key={bootstrap.data.company_id} session={bootstrap.data}/>}</section></>;
}
export function Workspace({session}:{session:Bootstrap}){
 const[params,setParams]=useSearchParams(),client=useQueryClient(),mobile=useMobileList();
 const period=params.get('period')??session.today.slice(0,7),view=params.get('view')==='accounts'?'accounts':'automation';
 const page=Math.max(1,Number(params.get('page')??1)||1),size=[10,20,50,100].includes(Number(params.get('per_page')??20))?Number(params.get('per_page')??20):20;
 const form=useForm<{period:string}>({defaultValues:{period}}),[lost,setLost]=useState(false),[epoch,setEpoch]=useState(0);
 useEffect(()=>form.reset({period}),[period]);
 const key=['closing-preview',session.company_id,period,view,size,mobile?'append':page,epoch];
 const query=useInfiniteQuery({queryKey:key,initialPageParam:mobile?1:page,queryFn:async({pageParam,signal})=>{
  const p=new URLSearchParams({period,page:String(view==='automation'?pageParam:1),account_page:String(view==='accounts'?pageParam:1),per_page:String(size)});
  const data=await read<Preview>('/snapshot?'+p,signal,session.company_id);
  if(data.snapshot.company_id!==session.company_id||data.snapshot.from.slice(0,7)!==period)throw new AccessError('Perusahaan atau periode berubah. Buka kembali halaman.');
  return data;
 },getNextPageParam:(last)=>{const s=last.snapshot,n=view==='automation'?s.page:s.account_page,total=view==='automation'?s.total_outstanding:s.total_accounts;return n*size<total?n+1:undefined;},retry:false});
 useEffect(()=>{if(query.error instanceof AccessError){setLost(true);void client.cancelQueries({queryKey:['closing-preview',session.company_id]});}},[query.error]);
 const pages=query.data?.pages??[],data=pages[0],last=pages.at(-1)?.snapshot;
 const changed=pages.some(p=>p.snapshot.snapshot_fingerprint!==data?.snapshot.snapshot_fingerprint);
 const outstanding=[...new Map(pages.flatMap(p=>p.snapshot.outstanding).map(r=>[`${r.module}/${r.document_id}/${r.version}/${r.ordinal}`,r])).values()];
 const accounts=[...new Map(pages.flatMap(p=>p.snapshot.accounts).map(r=>[r.code,r])).values()];
 const total=data?(view==='automation'?data.snapshot.total_outstanding:data.snapshot.total_accounts):0;
 const update=(values:Record<string,string>)=>{const p=new URLSearchParams(params);Object.entries(values).forEach(([k,v])=>p.set(k,v));p.set('page','1');setParams(p);};
 const more=()=>void query.fetchNextPage({cancelRefetch:false});
 const sentinel=useAppendObserver(mobile,!!query.hasNextPage,query.isFetching,query.isError||changed,more);
 const retry=()=>{setEpoch(e=>e+1);};
 if(lost)return <Alert variant="warning" role="alert">Sesi atau perusahaan berubah. Buka kembali halaman sebelum membaca data.</Alert>;
 return <article className="receiving-app closing-preview" aria-busy={query.isFetching}>
  <header><PageTitle>Pratinjau Tutup Buku</PageTitle><p>Periksa jurnal dan kewajiban otomatis. Halaman ini tidak mengubah atau mengunci buku.</p><small>{session.company_name}</small></header>
  <Form className="closing-filters" onSubmit={form.handleSubmit(v=>update({period:v.period}))}>
   <Form.Group><Form.Label htmlFor="closing-period">Periode</Form.Label><Form.Control id="closing-period" type="month" {...form.register('period',{required:true,pattern:/^\d{4}-\d{2}$/})}/></Form.Group>
   <Button type="submit">Lihat pratinjau</Button>
   <Form.Group><Form.Label htmlFor="closing-size">Tampilkan</Form.Label><Form.Select id="closing-size" value={size} onChange={e=>update({per_page:e.target.value})}>{[10,20,50,100].map(n=><option key={n}>{n}</option>)}</Form.Select></Form.Group>
  </Form>
  {form.formState.errors.period&&<p role="alert">Pilih bulan yang sah.</p>}
  <Nav role="tablist" variant="tabs" className="closing-sections" aria-label="Bagian pratinjau"><Nav.Item><Nav.Link as="button" id="closing-tab-automation" role="tab" aria-controls="closing-panel" aria-selected={view==='automation'} active={view==='automation'} onClick={()=>update({view:'automation'})}>Kelengkapan otomasi</Nav.Link></Nav.Item><Nav.Item><Nav.Link as="button" id="closing-tab-accounts" role="tab" aria-controls="closing-panel" aria-selected={view==='accounts'} active={view==='accounts'} onClick={()=>update({view:'accounts'})}>Saldo kanonis</Nav.Link></Nav.Item></Nav>
  {query.isPending&&<LoadingStatus/>}
  {query.isError&&<Alert variant="warning" role="alert">{query.error.message}<Button onClick={()=>void query.refetch()}>Coba lagi</Button></Alert>}
  {changed?<Alert variant="warning" role="alert">Data berubah saat halaman berikut dimuat. Muat ulang untuk membaca satu dasar data yang konsisten.<Button onClick={retry}>Muat ulang</Button></Alert>:data&&<>
   <p className="closing-cutoff">Tanggal buku {displayedDate(data.snapshot.from)} sampai {displayedDate(data.snapshot.cutoff)} · Asia/Jakarta</p>
   <div className="closing-summary"><section><span>Belum selesai</span><strong>{data.snapshot.total_outstanding}</strong><small>Rencana aktif pada cutoff</small></section><section><span>Mutasi debit</span><strong>{rupiah(data.snapshot.debit_minor)}</strong></section><section><span>Mutasi kredit</span><strong>{rupiah(data.snapshot.credit_minor)}</strong></section></div>
   <div className="closing-classification"><span>Operasional terverifikasi: {data.classification.operational_verified}</span><span>Struktural terverifikasi: {data.classification.structural_verified}</span><strong>Belum terklasifikasi: {data.classification.unresolved}</strong><p>Jumlah terverifikasi nol bukan berarti tidak ada aktivitas. Belum ada penanda universal; laba pra-penutupan belum dinyatakan final.</p></div>
   <section id="closing-panel" role="tabpanel" aria-labelledby={view==='automation'?'closing-tab-automation':'closing-tab-accounts'} aria-label={view==='automation'?'Kejadian yang belum selesai':'Saldo akun'}>
   {total===0?<p className="closing-empty">{view==='automation'?'Tidak ada kejadian belum selesai dalam cakupan rencana aktif pada cutoff ini. Ini bukan konfirmasi periode boleh ditutup.':'Belum ada saldo atau mutasi jurnal kanonis dalam cakupan.'}</p>:view==='automation'?<>
    <p>{total} kejadian belum selesai. Antrean kosong atau heartbeat siap tidak digunakan sebagai bukti selesai.</p>
    <ol className="closing-obligations">{outstanding.map(row=>{const href=source[row.module]?source[row.module]+row.document_id:null;const content=<><div><strong>{row.label}</strong><span>{labels[row.module]} · Kejadian {row.ordinal}</span></div><time dateTime={row.book_date}>{displayedDate(row.book_date)}</time><span className="badge text-bg-warning">{row.last_kind==='gagal'?'Tertahan':'Belum ada hasil sah'}</span><p>{row.reason||'Belum ada hasil sah yang sesuai rencana dan jurnal.'}</p></>;return <li key={`${row.module}/${row.document_id}/${row.version}/${row.ordinal}`}>{href?<a href={href}>{content}</a>:<div>{content}</div>}</li>;})}</ol>
   </>:<><div className="closing-account-table"><table className="table"><thead><tr><th>Akun</th><th>Saldo awal</th><th>Debit</th><th>Kredit</th><th>Saldo akhir</th></tr></thead><tbody>{accounts.map(a=><tr key={a.code}><th>{a.code} · {a.name}</th><td>{rupiah(a.opening_minor)}</td><td>{rupiah(a.debit_minor)}</td><td>{rupiah(a.credit_minor)}</td><td>{rupiah(a.ending_minor)}</td></tr>)}</tbody></table></div><ol className="closing-account-cards">{accounts.map(a=><li key={a.code}><strong>{a.code} · {a.name}</strong><dl><div><dt>Awal</dt><dd>{rupiah(a.opening_minor)}</dd></div><div><dt>Debit</dt><dd>{rupiah(a.debit_minor)}</dd></div><div><dt>Kredit</dt><dd>{rupiah(a.credit_minor)}</dd></div><div><dt>Akhir</dt><dd>{rupiah(a.ending_minor)}</dd></div></dl></li>)}</ol></>}
   <div ref={sentinel} aria-hidden="true"/>
   <nav aria-label="Halaman data pratinjau" className="closing-pagination">{mobile?query.hasNextPage&&<Button disabled={query.isFetching} onClick={more}>Muat berikutnya</Button>:<><Button disabled={page===1||query.isFetching} onClick={()=>{const p=new URLSearchParams(params);p.set('page',String(page-1));setParams(p);}}>Sebelumnya</Button><span>Halaman {view==='automation'?last?.page:last?.account_page} · {total} hasil</span><Button disabled={page*size>=total||query.isFetching} onClick={()=>{const p=new URLSearchParams(params);p.set('page',String(page+1));setParams(p);}}>Berikutnya</Button></>}</nav>
   </section>
   <details><summary>Cakupan dan batas pratinjau</summary><ul>{data.limitations.map(note=><li key={note}>{note}</li>)}</ul></details>
  </>}
 </article>;
}
