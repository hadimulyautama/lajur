import {useCallback,useEffect,useMemo,useRef,useState} from 'react';
import {useForm} from 'react-hook-form';
import {useNavigate} from 'react-router-dom';
import {SearchSelect,ChoiceAccessChanged,type Choice,type LoadChoices} from '../components/SearchSelect';
import {useDocumentGuard} from '../components/useDocumentGuard';
import {ApiError,accessChanged,call,date,forget,path,priceInput,priceMinor,remember,rupiah,scope,type Kind,type Schema,type Session} from './api';
type Values={date:string;amount:string;reference:string;reason:string};
type Ref=Schema['MoneySourceRef'];
type ChoiceData={source:Ref;remaining_minor:string};
const data=(v:Choice|null)=>v?.data as ChoiceData|undefined;
const initial=(source:Ref|null,label:string):Choice|null=>source?{value:source.document_id,label,data:{source,remaining_minor:'0'}satisfies ChoiceData}:null;
type Props={session:Session;order:Schema['MoneyOrder'];kind:Kind;stored?:Schema['MoneyDetail'];action?:'update'|'delete';invoice?:Schema['MoneyInvoice'];advanceLabel?:string;onAccessLost:()=>void;onUncertain:()=>void;onApplied:(ack:Schema['PurchaseApplied'])=>void};
export function AdvanceForm({session,order,kind,stored,action,invoice,advanceLabel,onAccessLost,onUncertain,onApplied}:Props){
 const navigate=useNavigate();const deleting=action==='delete';const old=stored?.command.input;
 const oldAdvance=old&&'cash_account'in old?old:null;
 const[ids]=useState(()=>({request_id:crypto.randomUUID(),event_id:crypto.randomUUID(),document_id:stored?.summary.document_id??crypto.randomUUID()}));
 const form=useForm<Values>({mode:'onChange',defaultValues:{date:old?.date??session.today,amount:old?.amount_minor?priceInput(old.amount_minor):'',reference:old?.reference??(kind==='advance'?'DP ':'Alokasi DP ')+order.number,reason:''}});
 const values=form.watch();
 const[cash,setCash]=useState<Choice|null>(oldAdvance?{value:oldAdvance.cash_account,label:oldAdvance.cash_account}:null);
 const[account,setAccount]=useState<Choice|null>(oldAdvance?{value:oldAdvance.advance_account,label:oldAdvance.advance_account}:null);
 const[dp,setDP]=useState<Choice|null>(()=>initial(stored?.command.source.advance??null,advanceLabel??'DP sumber'));
 const[target,setTarget]=useState<Choice|null>(()=>stored?initial(stored.command.source.invoice,stored.summary.invoice_number??'Tagihan sumber'):invoice?{value:invoice.document_id,label:invoice.number,data:{source:{document_id:invoice.document_id,version_id:invoice.event_id,revision:invoice.revision},remaining_minor:invoice.remaining_minor}satisfies ChoiceData}:null);
 const[choiceDirty,setChoiceDirty]=useState(false),[busy,setBusy]=useState(false),[uncertain,setUncertain]=useState(false),[saveError,setSaveError]=useState('');
 const[preview,setPreview]=useState<{key:string;value:Schema['MoneyPreview']}|null>(null),[previewError,setPreviewError]=useState(''),[checking,setChecking]=useState(false),[attempt,setAttempt]=useState(0);
 const lock=useRef(false);const completed=useRef(false);const guard=useDocumentGuard(form.formState.isDirty||choiceDirty,busy,uncertain);
 useEffect(()=>{if(advanceLabel)setDP(v=>v&&stored?.command.source.advance?.document_id===v.value?{...v,label:advanceLabel}:v);},[advanceLabel]);
 const source=useMemo<Schema['MoneySource']|null>(()=>kind==='advance'?{order:order.source,advance:null,invoice:null}:data(dp)&&data(target)?{order:order.source,advance:data(dp)!.source,invoice:data(target)!.source}:null,[kind,order.source,dp,target]);
 const command=useMemo<Schema['MoneyCommand']|null>(()=>{
  if(!source||action&&!values.reason.trim())return null;
  if(deleting)return {...ids,company_id:session.company_id,kind,action:'delete',revision:stored!.summary.revision,source,reason:values.reason.trim(),input:null};
  const amount=priceMinor(values.amount);
  if(!amount||BigInt(amount)<=0n||BigInt(amount)>100000000000000n||!values.date||!values.reference.trim()||kind==='advance'&&(!cash||!account))return null;
  const input={date:values.date,amount_minor:amount,reference:values.reference.trim()};
  return {...ids,company_id:session.company_id,kind,action:action??'create',revision:stored?.summary.revision??0,source,reason:values.reason.trim(),input:kind==='advance'?{...input,cash_account:cash!.value,advance_account:account!.value}:input};
 },[JSON.stringify(values),source,ids,session.company_id,kind,action,deleting,stored?.summary.revision,cash,account]);
 const key=JSON.stringify(command);
 useEffect(()=>{setPreview(null);setPreviewError('');if(!command||uncertain||!session.capabilities.write)return;const abort=new AbortController();const timer=setTimeout(()=>{setChecking(true);void call<Schema['MoneyPreview']>('/preview',session,abort.signal,command).then(value=>{if(!abort.signal.aborted)setPreview({key,value});}).catch(e=>{if(abort.signal.aborted)return;if(accessChanged(e))onAccessLost();else setPreviewError(e instanceof Error?e.message:'Dampak belum dapat dihitung.');}).finally(()=>{if(!abort.signal.aborted)setChecking(false);});},300);return()=>{clearTimeout(timer);abort.abort();setChecking(false);};},[key,attempt,uncertain,session.capabilities.write]);
 const load=useCallback((type:'cash'|'advance'):LoadChoices=>async(q,page,signal)=>{try{const r=await call<Schema['MoneyChoicePage']>('/choices?'+new URLSearchParams({kind:type,q,page:String(page),per_page:'20'}),session,signal);return {items:r.items,page:r.pagination.page,more:r.pagination.more};}catch(e){if(accessChanged(e)){onAccessLost();throw new ChoiceAccessChanged();}throw e;}},[session.actor_id,session.company_id]);
 const loadSources=useCallback((type:'advance'|'invoice'):LoadChoices=>async(q,page,signal)=>{try{
  if(type==='advance'){const r=await call<Schema['MoneySummaryPage']>('/orders/'+order.source.document_id+'/documents?'+new URLSearchParams({kind:'advance',q,page:String(page),per_page:'20'}),session,signal);return {page:r.pagination.page,more:r.pagination.more,items:r.items.map(v=>({value:v.document_id,label:v.number,description:v.status==='deleted'?'Dihapus':'Sisa '+rupiah(v.remaining_minor),disabled:v.status!=='active'||v.remaining_minor==='0',data:{source:{document_id:v.document_id,version_id:v.event_id,revision:v.revision},remaining_minor:v.remaining_minor}satisfies ChoiceData}))};}
  const r=await call<Schema['MoneyInvoicePage']>('/orders/'+order.source.document_id+'/invoices?'+new URLSearchParams({q,page:String(page),per_page:'20'}),session,signal);return {page:r.pagination.page,more:r.pagination.more,items:r.items.map(v=>({value:v.document_id,label:v.number,description:'Sisa '+rupiah(v.remaining_minor),disabled:v.remaining_minor==='0',data:{source:{document_id:v.document_id,version_id:v.event_id,revision:v.revision},remaining_minor:v.remaining_minor}satisfies ChoiceData}))};
 }catch(e){if(accessChanged(e)){onAccessLost();throw new ChoiceAccessChanged();}throw e;}},[session.actor_id,session.company_id,order.source.document_id]);
 const choose=(setter:(v:Choice|null)=>void)=>(v:Choice|null)=>{setter(v);setChoiceDirty(true);};
 const submit=form.handleSubmit(async()=>{
  if(lock.current||completed.current||!command||!preview||preview.key!==key||uncertain||!session.capabilities.write)return;
  lock.current=true;setBusy(true);setSaveError('');let sent=false;let unknown=false;let ack:Schema['PurchaseApplied']|undefined;
  try{remember(session,ids);sent=true;ack=await call<Schema['PurchaseApplied']>('/commands',session,undefined,{...command,fingerprint:preview.value.fingerprint},true);}
  catch(e){if(sent&&e instanceof ApiError&&e.detail.code==='write_unknown'){unknown=true;setUncertain(true);onUncertain();}else{forget(session);if(accessChanged(e))onAccessLost();else{setSaveError(e instanceof Error?e.message:'Transaksi belum disimpan. Isian tetap.');setPreview(null);setAttempt(v=>v+1);}}}
  finally{if(!unknown){lock.current=false;setBusy(false);}}
  if(ack){completed.current=true;lock.current=true;guard.release();forget(session);onApplied(ack);}
 });
 const cancel=()=>{if(guard.cancel())navigate(stored?'/dp/dokumen/'+stored.summary.document_id:path(order.source.document_id));};
 const selectedHint=kind==='allocation'&&!stored&&<p className="receiving-note">{dp&&<>Sisa DP pilihan: <strong>{rupiah(data(dp)?.remaining_minor??'0')}</strong>. </>}{target&&<>Sisa tagihan pilihan: <strong>{rupiah(data(target)?.remaining_minor??'0')}</strong>.</>}</p>;
 return <form onSubmit={submit} className="receiving-section" aria-busy={busy}><fieldset disabled={busy||uncertain} style={{border:0,padding:0,margin:0,minWidth:0}}>
  <div className="receiving-heading"><div><h2>{deleting?'Hapus':action?'Ubah':'Catat'} {kind==='advance'?'DP Pembelian':'alokasi DP'}</h2><p>{order.number} · {order.supplier.label}</p></div><button className="btn btn-outline-secondary" type="button" disabled={busy||uncertain} onClick={cancel}>← Kembali</button></div>
  {saveError&&<p role="alert" className="receiving-error">{saveError}</p>}
  {deleting?<p>Catatan lama dan jurnalnya tetap tersimpan. Hapus membalik pencatatan pada tanggal asal; ini bukan refund dari pemasok.</p>:<div className="field-grid">
   <label>Tanggal{action?' asal':''}<input type="date" max={session.today} min={order.date} readOnly={!!action} {...form.register('date',{required:true})}/></label>
   <label>Jumlah (Rp)<input type="text" inputMode="decimal" autoComplete="off" placeholder="Contoh: 20000000" {...form.register('amount',{required:true,validate:v=>{const n=priceMinor(v);return !!n&&BigInt(n)>0n&&BigInt(n)<=100000000000000n||'Masukkan jumlah lebih dari nol, tanpa pemisah ribuan.';}})} aria-invalid={!!form.formState.errors.amount} aria-describedby="advance-amount-error"/>{form.formState.errors.amount&&<span id="advance-amount-error" role="alert">{form.formState.errors.amount.message}</span>}</label>
   {kind==='advance'?<><SearchSelect label="Rekening pembayaran" scope={scope(session).join(':')+':cash'} value={cash} load={load('cash')} onChange={choose(setCash)} required disabled={busy} onAccessChanged={onAccessLost}/><SearchSelect label="Akun uang muka pemasok" scope={scope(session).join(':')+':advance'} value={account} load={load('advance')} onChange={choose(setAccount)} required disabled={busy} onAccessChanged={onAccessLost}/></>:<><SearchSelect label="DP sumber" scope={scope(session).join(':')+':'+order.source.document_id+':dp'} value={dp} load={loadSources('advance')} onChange={choose(setDP)} required disabled={busy||!!action} onAccessChanged={onAccessLost}/><SearchSelect label="Tagihan tujuan" scope={scope(session).join(':')+':'+order.source.document_id+':invoice'} value={target} load={loadSources('invoice')} onChange={choose(setTarget)} required disabled={busy||!!action} onAccessChanged={onAccessLost}/></>}
   <label>Referensi<input maxLength={240} {...form.register('reference',{required:true,maxLength:240})}/></label>
  </div>}
  {selectedHint}{kind==='allocation'&&!stored&&<p className="receiving-note">Tagihan harus berasal dari Pesanan ini. Jika belum ada DP, <button className="btn btn-link" type="button" onClick={()=>{if(guard.cancel())navigate(path(order.source.document_id)+'/baru/advance');}}>catat DP dahulu</button>.</p>}
  {action&&<label>Alasan {deleting?'hapus':'koreksi'}<textarea maxLength={240} {...form.register('reason',{required:true,maxLength:240})}/></label>}
  <section className="receiving-impact" aria-live="polite"><h3>Dampak sebelum Simpan</h3>{checking?<p role="status">Menghitung dampak…</p>:previewError?<><p role="alert">{previewError}</p><button type="button" className="btn btn-outline-secondary" onClick={()=>setAttempt(v=>v+1)}>Hitung lagi</button></>:preview?.key===key?<><p>{preview.value.message}</p><dl className="receiving-facts"><div><dt>Sisa DP Pesanan</dt><dd>{rupiah(preview.value.advance_before_minor)} → <strong>{rupiah(preview.value.advance_after_minor)}</strong></dd></div>{kind==='allocation'&&<div><dt>Sisa tagihan tujuan</dt><dd>{rupiah(preview.value.invoice_before_minor??'0')} → <strong>{rupiah(preview.value.invoice_after_minor??'0')}</strong></dd></div>}<div><dt>Sisa utang Pesanan</dt><dd>{rupiah(preview.value.payable_before_minor)} → <strong>{rupiah(preview.value.payable_after_minor)}</strong></dd></div><div><dt>Perubahan kas buku</dt><dd>{rupiah(preview.value.cash_change_minor)}</dd></div></dl><details><summary>Rincian jurnal</summary><div className="table-wrap"><table><thead><tr><th>Akun</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>{preview.value.journal.map((l,i)=><tr key={i}><td>{l.account}{l.leg==='reversal'?' · pembalik':''}</td><td>{rupiah(l.debit_minor)}</td><td>{rupiah(l.credit_minor)}</td></tr>)}</tbody></table></div></details></>:<p>Lengkapi isian untuk melihat saldo dan dampak transaksi.</p>}</section>
  <div className="receiving-actions"><button className={'btn btn-'+(deleting?'danger':'primary')} disabled={completed.current||busy||uncertain||checking||!command||!preview||preview.key!==key||!session.capabilities.write}>{completed.current?'Sudah disimpan':busy?'Menyimpan…':deleting?'Hapus':kind==='advance'?'Simpan DP':'Simpan Alokasi'}</button><button className="btn btn-outline-secondary" type="button" onClick={cancel} disabled={busy||uncertain}>Batal</button></div>
 </fieldset></form>;
}
