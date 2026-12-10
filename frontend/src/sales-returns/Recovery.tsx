import {useEffect,useRef,useState} from 'react';
import {useDocumentGuard} from '../components/useDocumentGuard';
import {ApiError,acknowledge,call,date,type ApplyCommand,type Pending,type Schema,type Session} from './api';
/** A missing receipt does not prove rollback. This screen only requests a read-only status proof with the saved intent;
 * retry/cancel must await the canonical durable-request contract, not a 404. */
export function SalesReturnRecovery({session,value,resolved}:{session:Session;value:Pending;resolved:(ack:Schema['SalesReturnApplied'])=>void}){
 const[busy,setBusy]=useState(false),[error,setError]=useState('');
 const lock=useRef(false),done=useRef(false),mounted=useRef(false);
 const guard=useDocumentGuard(false,busy,true);
 const command=JSON.parse(value.body)as ApplyCommand;
 const check=async(signal?:AbortSignal)=>{
  if(lock.current||done.current)return;lock.current=true;setBusy(true);setError('');
  try{
   const ack=await call<Schema['SalesReturnApplied']>('/requests/status',session,signal,command,false);
   if(signal?.aborted||!mounted.current)return;
   acknowledge(session,value,ack);done.current=true;guard.release();resolved(ack);
  }catch(e){
   if(signal?.aborted||!mounted.current)return;
   setError(e instanceof ApiError&&e.status===404?'Bukti penyimpanan belum ditemukan. Ini belum membuktikan transaksi gagal; pengiriman baru tetap ditahan.':e instanceof Error?e.message:'Hasil Simpan belum dapat dipastikan.');
  }finally{lock.current=false;if(mounted.current)setBusy(false);}
 };
 useEffect(()=>{mounted.current=true;const abort=new AbortController();void check(abort.signal);return()=>{mounted.current=false;abort.abort();};},[value.request_id]);
 return <section className="receiving-section" aria-busy={busy}>
  <h2>Periksa hasil Simpan Retur</h2><p role="status">Pengiriman baru ditahan sampai permintaan ini terkonfirmasi.</p>
  <dl className="receiving-facts"><div><dt>Tanggal retur</dt><dd>{date(command.input.returned_on)}</dd></div><div><dt>Tindakan</dt><dd>{{create:'Tambah retur',update:'Ubah retur',delete:'Hapus retur'}[command.action]}</dd></div><div><dt>Alasan</dt><dd>{command.reason}</dd></div></dl>
  {error&&<p role="alert">{error}</p>}
  <p>Periksa status permintaan yang sama. Jangan membuat transaksi pengganti atau menghapus catatan pemulihan sebelum hasilnya jelas.</p>
  <button type="button" className="btn btn-primary" disabled={busy||done.current} onClick={()=>void check()}>{busy?'Memeriksa…':'Periksa lagi'}</button>
  <details><summary>Identitas permintaan</summary><p>{value.request_id}</p></details>
 </section>;
}
