import {useState} from 'react';
import {keepPreviousData,useQuery} from '@tanstack/react-query';
import {Alert,Button} from 'react-bootstrap';
import {LoadingStatus} from '../components/LoadingStatus';
import {waktu} from '../components/waktu';
import {date,rupiah} from '../receiving/api';
import {call,type Schema,type Session} from './api';
import './asset-adjustment.scss';
type Item=Schema['HistoryItem'];
const titles:Record<Item['kind'],string>={renovasi:'Renovasi',ganti_komponen:'Penggantian komponen',pisah_komponen:'Pemisahan komponen',mulai_komponen:'Penyusutan komponen dimulai',hentikan_permanen:'Komponen dihentikan permanen'};
function Entry({item}:{item:Item}){
 const facts:[string,React.ReactNode][]=[];
 if(item.component)facts.push([item.kind==='ganti_komponen'?'Komponen lama':'Komponen',item.component]);
 if(item.created.length)facts.push([item.kind==='ganti_komponen'?'Komponen baru':'Komponen hasil',<ul key="c">{item.created.map((c,i)=><li key={i}>{c.name} · {rupiah(c.cost_minor)}</li>)}</ul>]);
 if(item.used_minor)facts.push(['Nilai yang dipakai',rupiah(item.used_minor)]);
 if(item.source)facts.push(['Sumber biaya',<a key="s" href={'/pembelian-aset/dokumen/'+item.source.document_id+'?tab=tagihan'}>{item.source.number}</a>]);
 if(item.start)facts.push(['Mulai penyusutan',date(item.start)]);
 facts.push(['Nilai buku',item.book_before_minor===item.book_after_minor?'Tetap '+rupiah(item.book_after_minor):rupiah(item.book_before_minor)+' menjadi '+rupiah(item.book_after_minor)]);
 facts.push(['Jurnal tambahan',item.journal??'Tidak ada'],['Alasan',item.reason],['Referensi bukti',item.reference],['Dicatat',waktu(item.recorded_at)]);
 return <li><details><summary><strong>{titles[item.kind]}</strong><span>Berlaku {date(item.effective)} · Revisi {item.revision}{item.current?' · Terbaru':''}</span></summary>
  <dl>{facts.map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></details></li>;
}
/** What was recorded, newest first. Reading only: it never offers an adjustment. */
export function AdjustmentHistory({expectedCompany,acquisitionId}:{expectedCompany:string;acquisitionId:string}){
 const[page,setPage]=useState(1),[size,setSize]=useState(10);
 const boot=useQuery({queryKey:['asset-adjustment-bootstrap',expectedCompany],queryFn:({signal})=>call<Session>('/bootstrap',null,signal),retry:false});
 const session=boot.data;
 const rows=useQuery({queryKey:['asset-adjustment-history',session?.actor_id,expectedCompany,acquisitionId,page,size],enabled:session?.company_id===expectedCompany,retry:false,placeholderData:keepPreviousData,
  queryFn:async({signal})=>{const v=await call<Schema['History']>('/acquisitions/'+acquisitionId+'/history?'+new URLSearchParams({page:String(page),per_page:String(size)}),session!,signal);if(v.company_id!==expectedCompany||v.acquisition_id!==acquisitionId)throw new Error('Perusahaan berubah. Buka kembali halaman.');return v;}});
 const error=boot.error??rows.error??(session&&session.company_id!==expectedCompany?new Error('Perusahaan berubah. Buka kembali halaman.'):null),data=error?undefined:rows.data;
 return <section className="asset-adjustment asset-adjustment-history" aria-labelledby="adjustment-history"><h2 id="adjustment-history">Riwayat penyesuaian</h2>
  {error?<Alert variant="warning" role="alert"><p>Riwayat penyesuaian belum dapat dimuat. {error.message}</p><Button variant="outline-primary" onClick={()=>void(boot.error?boot.refetch():rows.refetch())}>Coba lagi</Button></Alert>
  :!data?<LoadingStatus/>:<>{data.items.length?<ol aria-busy={rows.isPlaceholderData}>{data.items.map(i=><Entry key={i.revision} item={i}/>)}</ol>:<p>Belum ada penyesuaian.</p>}
  <div className="receiving-pagination"><label>Tampilkan<select aria-label="Jumlah per halaman" value={size} onChange={e=>{setSize(Number(e.target.value));setPage(1);}}>{[10,20,50,100].map(n=><option key={n}>{n}</option>)}</select></label><span>{data.pagination.total} penyesuaian</span>
   <Button variant="outline-secondary" disabled={page<=1||rows.isFetching} onClick={()=>setPage(page-1)}>Sebelumnya</Button><span>Halaman {page}</span><Button variant="outline-secondary" disabled={!data.pagination.more||rows.isFetching} onClick={()=>setPage(page+1)}>Berikutnya</Button></div></>}
 </section>;
}
