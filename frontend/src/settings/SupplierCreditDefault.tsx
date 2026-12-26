import {useEffect,useRef,useState} from 'react';
import {useQuery,useQueryClient} from '@tanstack/react-query';
import {ApiError,accessChanged,type Session} from '../supplier-money/api';
import {call as purchasing,type Schema} from '../purchasing/api';
import {SearchSelect,type Choice,type LoadChoices} from '../components/SearchSelect';
import type {InvalidPending} from '../components/exactRecovery';
import {readCredit,saveCredit,pendingCredit,rememberCredit,forgetCredit,type CreditPending} from './creditDefaultApi';
const key=(s:Session)=>['supplier-credit-default',s.actor_id,s.company_id];
const message=(e:unknown)=>e instanceof Error?e.message:'Akun kredit pemasok belum dapat diproses.';
/** Optional: purchase returns start from this account, and it can still be changed on each return. */
export function SupplierCreditDefaultWorkspace({session,checking=false}:{session:Session;checking?:boolean}){
 const cache=useQueryClient(),lock=useRef(false),mounted=useRef(true);
 const[held,setHeld]=useState<CreditPending|InvalidPending|null>(()=>pendingCredit(session));
 const q=useQuery({queryKey:key(session),queryFn:({signal})=>readCredit(session,signal),enabled:!held,retry:false});
 const[base,setBase]=useState<number|null>(null),[account,setAccount]=useState<Choice|null>(null),[reason,setReason]=useState('');
 const[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState(''),[lost,setLost]=useState(false),[repair,setRepair]=useState(false);
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
 useEffect(()=>{if(q.data&&!q.isFetching&&base===null&&!held){setBase(q.data.revision);setAccount(q.data.valid?q.data.account:null);setReason('');}},[q.data,q.isFetching,base,held]);
 useEffect(()=>{if(accessChanged(q.error))setLost(true);},[q.error]);
 const load:LoadChoices=(text,page,signal)=>purchasing<Schema['ChoicePage']>('/choices?'+new URLSearchParams({kind:'vendor_credit_account',q:text,page:String(page)}),session,signal);
 const run=async(p:CreditPending)=>{
  if(lock.current||checking||lost||!session.capabilities.write)return;
  lock.current=true;setBusy(true);setError('');setRepair(false);
  try{
   await cache.cancelQueries({queryKey:key(session)});await saveCredit(session,p);
   if(!mounted.current)return;
   if(!forgetCredit(session)){setHeld({invalid:true,message:'Akun tersimpan, tetapi pemulihan browser belum dapat dibersihkan. Jangan membuat permintaan baru.'});return;}
   setHeld(null);setBase(null);setNotice('Akun kredit pemasok tersimpan.');await cache.invalidateQueries({queryKey:key(session)});
  }catch(e){
   if(!mounted.current)return;if(accessChanged(e))setLost(true);setError(message(e));
   // Only a definite refusal of this same request reopens the form.
   if(e instanceof ApiError&&e.detail.request_id===p.request_id&&((e.status===422&&e.detail.code==='validation')||(e.status===409&&e.detail.code==='conflict'&&e.detail.fields.some(f=>f.field==='base_revision'))))setRepair(true);
  }finally{lock.current=false;if(mounted.current)setBusy(false);}
 };
 const stale=!!q.data&&base!==null&&base!==q.data.revision;
 const disabled=busy||checking||q.isFetching||!session.capabilities.write||stale;
 const submit=(event:React.FormEvent)=>{
  event.preventDefault();if(lock.current||disabled||lost||held||!q.data||!account||base===null||base>=1000000)return;
  try{const p=rememberCredit(session,{company_id:session.company_id,request_id:crypto.randomUUID(),kind:'supplier_credit_default',base_revision:base,credit_account:account.value,reason:reason.trim()});setHeld(p);setNotice('');void run(p);}catch(e){setError(message(e));}
 };
 const panel=(body:React.ReactNode)=><section className="panel purchase-settings purchase-default-settings" aria-label="Akun kredit pemasok" aria-busy={busy||checking}><h2>Akun kredit pemasok (opsional)</h2>{body}</section>;
 if(lost)return panel(<p role="alert">Sesi, akses atau perusahaan berubah. Buka kembali halaman pada perusahaan yang benar.</p>);
 if(held)return panel('invalid'in held?<p role="alert">{held.message}</p>:<><p role="status">Hasil Simpan perlu dipastikan sebelum membuat perubahan lain.</p><dl><div><dt>Akun kredit pemasok</dt><dd>{held.command.credit_account}</dd></div></dl>{error&&<p role="alert">{error}</p>}<div className="purchase-settings-actions"><button type="button" className="btn btn-primary" disabled={busy||checking||!session.capabilities.write} onClick={()=>void run(held)}>Periksa / kirim ulang akun yang sama</button>{repair&&<button type="button" className="btn btn-outline-secondary" disabled={busy||checking} onClick={()=>{if(!forgetCredit(session)){setError('Catatan browser belum dapat dibersihkan. Perubahan baru tetap ditahan.');return;}setHeld(null);setBase(null);setError('');setRepair(false);void cache.invalidateQueries({queryKey:key(session)});}}>Perbaiki pilihan akun</button>}</div></>);
 if(q.error)return panel(<><p role="alert">{message(q.error)}</p><button type="button" className="btn btn-outline-secondary" onClick={()=>void q.refetch()}>Coba muat lagi</button></>);
 if(!q.data||base===null)return panel(<p role="status">Memuat akun kredit pemasok…</p>);
 const current=q.data;
 return panel(<><p className="purchase-settings-intro">Terisi otomatis pada formulir Retur dan tetap dapat diganti di sana. Tanpa pengaturan ini, akun dipilih pada setiap retur.</p>
  {!current.account?<p role="status">Belum ditetapkan.</p>:current.valid?<p role="status">Tersimpan: {current.account.label}</p>:<p role="alert">Akun tersimpan, {current.account.label}, {current.issue==='inactive'?'sudah nonaktif':'tidak memenuhi syarat untuk retur'}. Pilih akun lain.</p>}
  <form onSubmit={submit}><fieldset disabled={disabled}>
   <SearchSelect label="Akun kredit pemasok" value={account} onChange={setAccount} load={load} scope={session.company_id+':supplier-credit-default'} required disabled={disabled} onAccessChanged={()=>setLost(true)} hint="Akun aset untuk nilai retur yang belum diterima uangnya. Ketik nama atau kode."/>
   <label className="purchase-settings-reason">Alasan pemilihan<textarea rows={2} maxLength={240} required value={reason} onChange={e=>setReason(e.target.value)}/></label></fieldset>
   <p className="purchase-settings-note">Berlaku untuk retur baru. Retur yang sudah tercatat tidak berubah.</p>
   {stale&&<p role="alert">Pengaturan berubah sejak formulir dibuka. <button type="button" className="btn btn-outline-secondary" onClick={()=>setBase(null)}>Gunakan yang terbaru</button></p>}
   {error&&<p role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
   <button className="btn btn-primary" type="submit" disabled={disabled||base>=1000000||!account||account.value===current.account?.value||!reason.trim()}>Simpan akun kredit</button>
  </form></>);
}
