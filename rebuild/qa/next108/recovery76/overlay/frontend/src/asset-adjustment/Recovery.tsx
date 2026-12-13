import {useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import {Alert,Button} from 'react-bootstrap';
import {LoadingStatus} from '../components/LoadingStatus';
import {rupiah,date} from '../receiving/api';
import {call,pending,type Session,type Schema} from './api';
import './asset-adjustment.scss';
/** Recovery build only: no command/preview, nonce deletion or automatic retry. */
export function AssetRecoveryApp({expectedCompany,acquisitionId}:{expectedCompany:string;acquisitionId:string}){
 const boot=useQuery({queryKey:['asset-adjustment-recovery-bootstrap',expectedCompany],queryFn:({signal})=>call<Session>('/bootstrap',null,signal),retry:false});
 if(boot.error)return <Alert variant="warning">{boot.error.message}<Button onClick={()=>void boot.refetch()}>Coba lagi</Button></Alert>;
 if(!boot.data)return <LoadingStatus/>;
 if(boot.data.company_id!==expectedCompany)return <Alert variant="warning">Perusahaan berubah. Buka kembali halaman.</Alert>;
 if(!boot.data.capabilities.read)return <Alert variant="warning">Akses baca aset tidak tersedia.</Alert>;
 return <AssetRecoveryWorkspace key={boot.data.actor_id+'/'+boot.data.company_id+'/'+acquisitionId} session={boot.data} acquisitionId={acquisitionId}/>;
}
export function AssetRecoveryWorkspace({session,acquisitionId}:{session:Session;acquisitionId:string}){
 const [uncertain]=useState(()=>pending(session));
 const book=useQuery({queryKey:['asset-adjustment-recovery',session.actor_id,session.company_id,acquisitionId],queryFn:async({signal})=>{
  const value=await call<Schema['Book']>('/acquisitions/'+acquisitionId,session,signal);
  if(value.company_id!==session.company_id||value.acquisition_id!==acquisitionId)throw new Error('Sumber atau perusahaan tidak cocok.');
  return value;
 },retry:false,enabled:session.capabilities.read});
 return <section className="asset-adjustment"><header><h1>Detail Aset</h1><p>Penyesuaian baru sementara tidak tersedia. Catatan aset dan jurnal sebelumnya tetap dipertahankan.</p></header>
 {uncertain&&<Alert variant="warning" role="alert">Ada permintaan sebelumnya yang hasilnya perlu diperiksa. Catatan permintaan tetap disimpan; jangan membuat pengganti.{uncertain.request_id&&<span> Permintaan <code>{uncertain.request_id}</code></span>}</Alert>}
 {book.error&&<Alert variant="warning" role="alert">{book.error.message}<Button onClick={()=>void book.refetch()}>Muat ulang aset</Button></Alert>}
 {!book.data&&!book.error&&session.capabilities.read&&<LoadingStatus/>}
 {book.data&&<><h2>{book.data.name}</h2>{book.data.verified?<><p>Nilai buku {rupiah(book.data.book_minor)} · Revisi {book.data.revision}</p><ul className="asset-components">{book.data.components.map(c=><li key={c.id}><strong>{c.name}</strong><span>Perolehan {rupiah(c.cost_minor)} · Akumulasi {rupiah(c.accumulated_minor)}</span><small>{c.stop?'Dihentikan '+date(c.stop):c.start?'Mulai '+date(c.start):book.data!.mode==='tanpa'?'Tanpa Penyusutan':'Belum Dimulai'}</small></li>)}</ul></>:<Alert variant="warning" role="alert">Nilai aset perlu direkonsiliasi. Angka sebelumnya tidak digunakan sebagai pengganti.</Alert>}</>}
 </section>;
}
