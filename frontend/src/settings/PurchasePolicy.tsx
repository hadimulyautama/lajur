import {DefaultAccountsWorkspace} from './DefaultAccounts';
import {SupplierCreditDefaultWorkspace} from './SupplierCreditDefault';
import {useEffect,useRef,useState} from 'react';
import {QueryClient,QueryClientProvider,useQuery,useQueryClient} from '@tanstack/react-query';
import {call,accessChanged,type Session} from '../supplier-money/api';
import {readPolicy,savePolicy,policyStatus,pendingPolicy,rememberPolicy,forgetPolicy,fromReceipt,type Policy,type Receipt,type Pending} from './policyApi';
import type {InvalidPending} from '../components/exactRecovery';
import './policy.css';
const client=new QueryClient({defaultOptions:{queries:{retry:false,refetchOnWindowFocus:true}}});
const key=(s:Session)=>['purchase-policy',s.actor_id,s.company_id];
const message=(e:unknown)=>e instanceof Error?e.message:'Pengaturan belum dapat diproses.';
function ErrorState({error,retry}:{error:unknown;retry?:()=>void}){return <section className="panel purchase-settings"><p role="alert">{message(error)}</p>{retry&&<button className="btn btn-outline-secondary" onClick={retry}>Coba lagi</button>}</section>;}
export function PurchasePolicyWorkspace({session,checking=false}:{session:Session;checking?:boolean}){
 const cache=useQueryClient();
 const[held,setHeld]=useState<Pending|InvalidPending|null>(()=>pendingPolicy(session));
 const q=useQuery({queryKey:key(session),queryFn:({signal})=>readPolicy(session,signal),enabled:!held});
 const[desired,setDesired]=useState(false),[base,setBase]=useState<number|null>(null),[reason,setReason]=useState('');
 const[busy,setBusy]=useState(false),[notice,setNotice]=useState(''),[error,setError]=useState(''),[lost,setLost]=useState(false),[repair,setRepair]=useState<Policy>();
 const lock=useRef(false),mounted=useRef(true);
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
 useEffect(()=>{if(q.data&&base===null&&!held){setDesired(q.data.order_required);setBase(q.data.revision);}},[q.data,base,held]);
 useEffect(()=>{if(accessChanged(q.error))setLost(true);},[q.error]);
 const adopt=(p:Policy)=>{cache.setQueryData(key(session),p);setDesired(p.order_required);setBase(p.revision);setReason('');};
 const acknowledge=(r:Receipt)=>{
  if(!forgetPolicy(session)){setHeld({invalid:true,message:'Pengaturan sudah tercatat, tetapi catatan browser belum dapat dibersihkan. Jangan membuat pengganti.'});return;}
  adopt(fromReceipt(r));setHeld(null);setRepair(undefined);setNotice(r.committed_revision<r.revision?'Permintaan sudah tercatat. Pengaturan terkini berasal dari perubahan berikutnya.':'Pengaturan Pembelian tersimpan.');setError('');
 };
 const failed=(e:unknown)=>{if(accessChanged(e))setLost(true);setError(message(e));};
 const execute=async(p:Pending)=>{
  if(lock.current||checking||lost||!session.capabilities.write)return;
  lock.current=true;setBusy(true);setError('');setRepair(undefined);
  try{await cache.cancelQueries({queryKey:key(session)});const r=await savePolicy(session,p);if(mounted.current)acknowledge(r);}catch(e){if(mounted.current)failed(e);}
  finally{lock.current=false;if(mounted.current)setBusy(false);}
 };
 const submit=async(e:React.FormEvent)=>{
  e.preventDefault();if(lock.current||checking||lost||held||q.isFetching||!session.capabilities.write||!q.data?.can_edit||base===null||base>=1000000||base!==q.data.revision||desired===q.data.order_required)return;
  try{const command={company_id:session.company_id,request_id:crypto.randomUUID(),kind:'purchase_policy' as const,base_revision:base,order_required:desired,reason:reason.trim()};const p=rememberPolicy(session,command);setHeld(p);setNotice('');await execute(p);}catch(e){failed(e);}
 };
 const check=async(p:Pending)=>{
  if(lock.current||checking||lost)return;lock.current=true;setBusy(true);setError('');setRepair(undefined);
  try{const s=await policyStatus(session,p.request_id);if(!mounted.current)return;if(s.status==='committed')acknowledge(s.receipt);
   else if(s.policy.revision>p.command.base_revision){setRepair(s.policy);setNotice('Pengaturan telah berubah dan permintaan lama belum tercatat. Gunakan isian terbaru untuk memperbaiki.');}
   else setNotice('Belum ada bukti Simpan. Pertahankan permintaan ini; periksa lagi atau kirim ulang isian yang sama.');
  }catch(e){if(mounted.current)failed(e);}finally{lock.current=false;if(mounted.current)setBusy(false);}
 };
 if(lost)return <ErrorState error={new Error('Sesi, akses atau perusahaan berubah. Muat ulang halaman pada perusahaan yang benar.')}/>;
 if(held){
  if('invalid'in held)return <ErrorState error={new Error(held.message)}/>;
  return <section className="panel purchase-settings" aria-label="Pemulihan pengaturan Pembelian" aria-busy={busy}><p className="purchase-settings-eyebrow">Pembelian</p><p role="status">Hasil Simpan perlu dipastikan sebelum membuat perubahan baru.</p>
   <dl><div><dt>Pemesanan</dt><dd>{held.command.order_required?'Wajib':'Opsional'}</dd></div><div><dt>Alasan</dt><dd>{held.command.reason}</dd></div></dl>
   {notice&&<p role="status">{notice}</p>}{error&&<p role="alert">{error}</p>}
   <div className="purchase-settings-actions"><button className="btn btn-primary" disabled={busy||checking} onClick={()=>void check(held)}>Periksa hasil Simpan</button><button className="btn btn-outline-secondary" disabled={busy||checking||!session.capabilities.write} onClick={()=>void execute(held)}>Kirim ulang isian yang sama</button>
    {repair&&<button className="btn btn-outline-secondary" disabled={busy||checking} onClick={()=>{if(!forgetPolicy(session)){setError('Catatan browser belum dapat dibersihkan. Perubahan baru tetap ditahan.');return;}adopt(repair);setHeld(null);setRepair(undefined);setNotice('Isian terbaru dimuat. Periksa sebelum menyimpan.');}}>Perbaiki isian</button>}</div>
  </section>;
 }
 if(q.error)return <ErrorState error={q.error} retry={()=>void q.refetch()}/>;
 if(!q.data||base===null)return <section className="panel purchase-settings"><p role="status">Memuat pengaturan Pembelian…</p></section>;
 const stale=base!==q.data.revision,canWrite=session.capabilities.write&&q.data.can_edit&&base<1000000;
 return <section className="panel purchase-settings" aria-label="Pengaturan Pembelian" aria-busy={busy||checking}><p className="purchase-settings-eyebrow">Pembelian · {session.company_name}</p>
  <form onSubmit={e=>void submit(e)}><fieldset disabled={busy||checking||q.isFetching||!canWrite||stale}><legend>Alur Pembelian</legend><p className="purchase-settings-intro">Tentukan apakah pembelian baru harus dibuat dari Pemesanan.</p>
   <div className="purchase-settings-options">{([{value:false,label:'Opsional',copy:'Pembelian dapat dimulai langsung dari Tagihan.'},{value:true,label:'Wajib',copy:'Pemesanan yang sah diperlukan sebelum pembelian baru diposting.'}]as const).map(o=><label className={'purchase-settings-option'+(desired===o.value?' selected':'')} key={o.label}><input type="radio" name="order-policy" checked={desired===o.value} onChange={()=>setDesired(o.value)}/><span><strong>{o.label}</strong><small>{o.copy}</small></span></label>)}</div>
   <label className="purchase-settings-reason">Alasan perubahan<textarea rows={2} maxLength={240} required value={reason} onChange={e=>setReason(e.target.value)} placeholder="Jelaskan alasan perubahan alur"/></label></fieldset>
   <p className="purchase-settings-note">Berlaku untuk pembelian dan posting baru. Dokumen yang sudah tercatat tetap mengikuti riwayatnya.</p>
   {stale&&<p role="alert">Pengaturan diubah sejak formulir dibuka. <button type="button" className="btn btn-outline-secondary" onClick={()=>adopt(q.data!)}>Gunakan pengaturan terbaru</button></p>}
   {!canWrite&&<p role="status">Perubahan pengaturan belum diaktifkan untuk sesi ini.</p>}
   {error&&<p role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
   <div className="purchase-settings-actions"><button className="btn btn-primary" type="submit" disabled={busy||checking||q.isFetching||!canWrite||stale||desired===q.data.order_required||!reason.trim()}>Simpan pengaturan</button></div>
  </form></section>;
}
function Application(){
 const q=useQuery({queryKey:['purchase-policy-bootstrap'],queryFn:({signal})=>call<Session>('/bootstrap',null,signal)}),first=useRef<Session|null>(null);
 if(q.data&&!first.current)first.current=q.data;
 if(q.error)return <ErrorState error={q.error} retry={()=>void q.refetch()}/>;
 if(!q.data)return <section className="panel purchase-settings"><p role="status">Memeriksa sesi…</p></section>;
 if(first.current&&(q.data.actor_id!==first.current.actor_id||q.data.company_id!==first.current.company_id))return <ErrorState error={new Error('Sesi atau perusahaan berubah. Muat ulang halaman untuk melanjutkan.')}/>;
 return <><PurchasePolicyWorkspace key={q.data.actor_id+':'+q.data.company_id} session={q.data} checking={q.isFetching}/><DefaultAccountsWorkspace key={'defaults:'+q.data.actor_id+':'+q.data.company_id} session={q.data} checking={q.isFetching}/><SupplierCreditDefaultWorkspace key={'credit:'+q.data.actor_id+':'+q.data.company_id} session={q.data} checking={q.isFetching}/></>;
}
export function PurchasePolicyRoot(){return <QueryClientProvider client={client}><Application/></QueryClientProvider>;}
