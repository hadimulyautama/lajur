import {useEffect,useRef,useState} from 'react';
import {useQuery,useQueryClient} from '@tanstack/react-query';
import {ApiError,accessChanged,type Session} from '../supplier-money/api';
import {readDefaults,saveDefaults,pendingDefaults,rememberDefaults,forgetDefaults,type Pending} from './defaultsApi';
import type {InvalidPending} from '../components/exactRecovery';
const key=(s:Session)=>['purchase-defaults-admin',s.actor_id,s.company_id];
const message=(e:unknown)=>e instanceof Error?e.message:'Pemetaan akun belum dapat diproses.';
export function DefaultAccountsWorkspace({session,checking=false}:{session:Session;checking?:boolean}){
 const cache=useQueryClient(),lock=useRef(false),mounted=useRef(true);
 const[held,setHeld]=useState<Pending|InvalidPending|null>(()=>pendingDefaults(session));
 const q=useQuery({queryKey:key(session),queryFn:({signal})=>readDefaults(session,signal),enabled:!held,retry:false});
 const[base,setBase]=useState<number|null>(null),[advance,setAdvance]=useState(''),[payable,setPayable]=useState(''),[reason,setReason]=useState('');
 const[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState(''),[lost,setLost]=useState(false),[repair,setRepair]=useState(false);
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
 useEffect(()=>{if(q.data&&!q.isFetching&&base===null&&!held&&q.data.purchase_defaults_issue!=='invalid'){
  const p=q.data.purchase_defaults;setBase(p?.revision??0);setAdvance(p?.advance_account.value??'');setPayable(p?.payable_account.value??'');setReason('');
 }},[q.data,q.isFetching,base,held]);
 useEffect(()=>{if(accessChanged(q.error))setLost(true);},[q.error]);
 const run=async(p:Pending)=>{
  if(lock.current||checking||lost||!session.capabilities.write)return;
  lock.current=true;setBusy(true);setError('');setRepair(false);
  try{
   await cache.cancelQueries({queryKey:key(session)});await saveDefaults(session,p);
   if(!mounted.current)return;
   if(!forgetDefaults(session)){setHeld({invalid:true,message:'Pemetaan tersimpan, tetapi pemulihan browser belum dapat dibersihkan. Jangan membuat permintaan baru.'});return;}
   setHeld(null);setBase(null);setNotice('Pemetaan akun Pembelian tersimpan. Riwayat transaksi sebelumnya tetap.');await cache.invalidateQueries({queryKey:key(session)});
  }catch(e){
   if(!mounted.current)return;if(accessChanged(e))setLost(true);setError(message(e));
   // A matching, authenticated, definite pre-commit refusal permits editing.
   // Unknown outcomes retain the exact request/body across reload and retry.
   if(e instanceof ApiError&&e.detail.request_id===p.request_id&&((e.status===422&&e.detail.code==='validation')||(e.status===409&&e.detail.code==='conflict'&&e.detail.fields.some(f=>f.field==='base_revision'))))setRepair(true);
  }finally{lock.current=false;if(mounted.current)setBusy(false);}
 };
 const submit=(event:React.FormEvent)=>{
  event.preventDefault();if(lock.current||checking||lost||held||q.isFetching||!q.data||!session.capabilities.write||base===null||base>=1000000||q.data.purchase_defaults_issue==='invalid'||base!==(q.data.purchase_defaults?.revision??0))return;
  try{const command={company_id:session.company_id,request_id:crypto.randomUUID(),kind:'purchase_defaults' as const,base_revision:base,advance_account:advance.trim(),payable_account:payable.trim(),reason:reason.trim()};const p=rememberDefaults(session,command);setHeld(p);setNotice('');void run(p);}catch(e){setError(message(e));}
 };
 const common=<><p className="purchase-settings-eyebrow">Akun default Pembelian</p><h2>Pemetaan uang muka dan utang</h2></>;
 if(lost)return <section className="panel purchase-settings purchase-default-settings">{common}<p role="alert">Sesi, akses atau perusahaan berubah. Buka kembali halaman pada perusahaan yang benar.</p></section>;
 if(held)return <section className="panel purchase-settings purchase-default-settings" aria-label="Pemulihan pemetaan akun Pembelian" aria-busy={busy}>{common}{'invalid'in held?<p role="alert">{held.message}</p>:<><p role="status">Hasil Simpan pemetaan perlu dipastikan sebelum membuat perubahan lain.</p><dl><div><dt>Akun DP</dt><dd>{held.command.advance_account}</dd></div><div><dt>Akun utang</dt><dd>{held.command.payable_account}</dd></div></dl>{error&&<p role="alert">{error}</p>}<div className="purchase-settings-actions"><button type="button" className="btn btn-primary" disabled={busy||checking||!session.capabilities.write} onClick={()=>void run(held)}>Periksa / kirim ulang pemetaan yang sama</button>{repair&&<button type="button" className="btn btn-outline-secondary" disabled={busy||checking} onClick={()=>{if(!forgetDefaults(session)){setError('Catatan browser belum dapat dibersihkan.');return;}setHeld(null);setBase(null);setError('');setRepair(false);void q.refetch();}}>Perbaiki isian pemetaan</button>}</div></>}</section>;
 if(q.error)return <section className="panel purchase-settings purchase-default-settings">{common}<p role="alert">{message(q.error)}</p><button type="button" onClick={()=>void q.refetch()}>Coba muat pemetaan lagi</button></section>;
 if(q.data?.purchase_defaults_issue==='invalid')return <section className="panel purchase-settings purchase-default-settings">{common}<p role="alert">Akun pada pemetaan sebelumnya sudah tidak berlaku. Periksa status dan klasifikasinya pada Daftar Akun. Riwayat tetap dipertahankan; pemetaan tidak ditebak.</p></section>;
 if(!q.data||base===null)return <section className="panel purchase-settings purchase-default-settings">{common}<p role="status">Memuat pemetaan akun…</p></section>;
 const current=q.data.purchase_defaults,stale=base!==(current?.revision??0),unchanged=!!current&&advance.trim()===current.advance_account.value&&payable.trim()===current.payable_account.value,disabled=busy||checking||q.isFetching||!session.capabilities.write||stale;
 return <section className="panel purchase-settings purchase-default-settings" aria-label="Pemetaan akun Pembelian" aria-busy={busy||checking}>{common}
  <p className="purchase-settings-intro">Administrator menetapkan akun satu kali per perusahaan. Operator memilih rekening pembayaran pada dokumen; akun uang muka mengikuti pemetaan ini.</p>
  {current?<p role="status">Tersimpan: {current.advance_account.label} · Utang: {current.payable_account.label}</p>:<p role="status">Belum ada pemetaan. Lengkapi akun DP dan utang sebelum mencatat uang muka.</p>}
  <form onSubmit={submit}><fieldset disabled={disabled}><div className="purchase-default-fields">
   <div><label htmlFor="purchase-default-advance">Kode akun uang muka pemasok</label><input aria-describedby="purchase-default-advance-help" id="purchase-default-advance" autoComplete="off" maxLength={80} required value={advance} onChange={e=>setAdvance(e.target.value)}/><small id="purchase-default-advance-help">Aset debit yang aktif dan terinci; bukan Kas, Piutang, atau Persediaan.</small></div>
   <div><label htmlFor="purchase-default-payable">Kode akun utang pemasok</label><input aria-describedby="purchase-default-payable-help" id="purchase-default-payable" autoComplete="off" maxLength={80} required value={payable} onChange={e=>setPayable(e.target.value)}/><small id="purchase-default-payable-help">Liabilitas kredit yang aktif dan terinci pada perusahaan ini.</small></div>
  </div><label className="purchase-settings-reason">Alasan pemetaan<textarea rows={2} maxLength={240} required value={reason} onChange={e=>setReason(e.target.value)}/></label></fieldset>
  <p className="purchase-settings-note">Gunakan kode dari Daftar Akun. Server memeriksa klasifikasi dan kepemilikan akun. Perubahan berlaku untuk transaksi baru dan tidak mengganti akun pada transaksi lama.</p>
  {stale&&<p role="alert">Pemetaan berubah sejak formulir dibuka. <button type="button" onClick={()=>setBase(null)}>Gunakan pemetaan terbaru</button></p>}
  {error&&<p role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
  <button className="btn btn-primary" type="submit" disabled={disabled||base>=1000000||unchanged||!advance.trim()||!payable.trim()||advance.trim()===payable.trim()||!reason.trim()}>Simpan pemetaan akun</button>
  </form></section>;
}
