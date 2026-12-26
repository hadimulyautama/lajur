import {useCallback,useEffect,useMemo,useRef,useState} from 'react';
import {useQuery} from '@tanstack/react-query';
import {useForm} from 'react-hook-form';
import {DateField} from '../components/DateField';
import {SearchSelect,ChoiceAccessChanged,type Choice,type LoadChoices} from '../components/SearchSelect';
import type {Preset} from './usePreset';
import {useDocumentGuard} from '../components/useDocumentGuard';
import {ApiError,accessChanged,call,forget,pending,priceInput,priceMinor,remember,rupiah,scope,date,type Schema,type Session,type Pending} from './api';
type Kind=Schema['DirectGoodsMoneyKind'];
type Command=Schema['DirectGoodsAdvanceCommand']|Schema['DirectGoodsAllocationCommand'];
type WriteCommand=Extract<Schema['WriteSupplierMoneyCommand'],{kind:Kind}>;
type Props={session:Session;kind:Kind;draft?:Pending;onApplied:(value:Schema['PurchaseApplied'])=>void;onUncertain:(value:Pending)=>void;onAccessLost:()=>void;onCancel:()=>void;preset?:Preset};
type Values={date:string;amount:string;reference:string};
type PaidPick=Pick<Schema['DirectGoodsPaidAdvance'],'source'>&Partial<Pick<Schema['DirectGoodsPaidAdvance'],'remaining_minor'>>;
type InvoicePick=Pick<Schema['Invoice'],'source'>&Partial<Pick<Schema['Invoice'],'remaining_minor'>>;
const versionChoice=(x:Schema['Invoice']|Schema['DirectGoodsPaidAdvance']):Choice=>({value:x.source.document_id+':'+x.source.version_id+':'+x.source.revision,label:x.number,description:'Sisa '+rupiah(x.remaining_minor),disabled:x.remaining_minor==='0',data:x});
const paidChoice=(x:Schema['DirectGoodsPaidAdvance'])=>versionChoice(x),invoiceChoice=(x:Schema['Invoice'])=>versionChoice(x);
const minor=(raw:string)=>{const n=priceMinor(raw);return n&&BigInt(n)<=100000000000000n?n:null;};
const same=(a:{document_id:string;version_id:string;revision:number},b:{document_id:string;version_id:string;revision:number})=>a.document_id===b.document_id&&a.version_id===b.version_id&&a.revision===b.revision;
const exceeds=(value:string,balance:string|undefined)=>balance!==undefined&&(!/^(0|[1-9][0-9]*)$/.test(balance)||BigInt(value)>BigInt(balance));
function Impact({value:v}:{value:Schema['DirectGoodsMoneyPreview']}){
 return <section className="receiving-impact" aria-label="Dampak sebelum Simpan"><h3>Dampak sebelum Simpan</h3><p>{v.message}</p><p>{v.supplier.label} · {date(v.date)}</p>
 <dl className="receiving-facts"><div><dt>Jumlah transaksi</dt><dd>{rupiah(v.amount_minor)}</dd></div><div><dt>Perubahan kas buku</dt><dd>{rupiah(v.cash_change_minor)}</dd></div></dl>
 {!!v.cash_effects.length&&<ul className="receiving-history">{v.cash_effects.map(x=><li key={x.account.value}>{x.account.label}: {rupiah(x.change_minor)}</li>)}</ul>}
 {!!v.advance_effects.length&&<ul className="receiving-history">{v.advance_effects.map(x=><li key={x.source.document_id}>{x.number} · Sisa DP {rupiah(x.before_minor)} → {rupiah(x.after_minor)}</li>)}</ul>}
 {!!v.invoice_effects.length&&<ul className="receiving-history">{v.invoice_effects.map(x=><li key={x.source.document_id}>{x.number} · Sisa tagihan {rupiah(x.before_minor)} → {rupiah(x.after_minor)}</li>)}</ul>}
 <details><summary>Rincian jurnal</summary><div className="table-wrap"><table><thead><tr><th>Akun</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>{v.journal.map((x,i)=><tr key={i}><td>{x.label}</td><td>{rupiah(x.debit_minor)}</td><td>{rupiah(x.credit_minor)}</td></tr>)}</tbody></table></div></details></section>;
}
/** Create-only direct Goods form. Every balance/default/posting decision is owned by the canonical server. */
export function DirectGoodsForm({session,kind,draft,onApplied,onUncertain,onAccessLost,onCancel,preset}:Props){
 const advanceMode=kind==='direct_goods_advance';
 const old=draft?.command.kind===kind&&draft.command.action==='create'?draft.command:undefined;
 const oldAdvance=old?.kind==='direct_goods_advance'?old.input:undefined,oldAllocation=old?.kind==='direct_goods_allocation'?old.input:undefined;
 const [ids]=useState(()=>({request_id:crypto.randomUUID(),event_id:crypto.randomUUID(),document_id:crypto.randomUUID()}));
 const firstScope=useRef(scope(session).join(':'));const changedScope=firstScope.current!==scope(session).join(':');
 const [initialPending]=useState(()=>pending(session));const [uncertain,setUncertain]=useState(!!initialPending);
 const [busy,setBusy]=useState(false),[accessHold,setAccessHold]=useState(false),[dirty,setDirty]=useState(false),[error,setError]=useState('');
 const [fields,setFields]=useState<Schema['Error']['fields']>([]);const changedByUser=useRef(false),notified=useRef(false);
 const form=useForm<Values>({mode:'onChange',defaultValues:{date:old?.input?.date??session.today,amount:old?.input?priceInput(old.input.amount_minor):'',reference:old?.input?.reference??''}});
 const v=form.watch();const amount=minor(v.amount);
 const [supplier,setSupplier]=useState<Choice|null>(oldAdvance?{value:oldAdvance.supplier_id,label:draft!.display.label}:old?null:preset?.supplier??null);
 const [cash,setCash]=useState<Choice|null>(oldAdvance?{value:oldAdvance.cash_account,label:oldAdvance.cash_account}:null);
 const [paid,setPaid]=useState<Choice|null>(oldAllocation?{value:oldAllocation.advance.document_id,label:'DP sumber tersimpan',data:{source:{scope:'direct_goods_advance',...oldAllocation.advance}}}:preset?.paid?paidChoice(preset.paid):null);
 const [invoice,setInvoice]=useState<Choice|null>(oldAllocation?{value:oldAllocation.invoice.document_id,label:'Tagihan sumber tersimpan',data:{source:oldAllocation.invoice}}:preset?.invoice?.source.scope==='direct_goods'?invoiceChoice(preset.invoice):null);
 const defaults=useQuery({queryKey:['direct-goods-defaults',...scope(session)],queryFn:({signal})=>call<Schema['PurchaseDefaultsReply']>('/purchase-defaults',session,signal),enabled:advanceMode});
 const profile=defaults.data?.purchase_defaults;const defaultReady=!!profile&&profile.company_id===session.company_id&&profile.revision>0&&!defaults.data?.purchase_defaults_issue;
 useEffect(()=>{if((changedScope||accessChanged(defaults.error))&&!notified.current){notified.current=true;setAccessHold(true);onAccessLost();}},[changedScope,defaults.error,onAccessLost]);
 useEffect(()=>{if(initialPending&&!('invalid'in initialPending))onUncertain(initialPending);},[]);
 useEffect(()=>{if(!oldAllocation)return;const abort=new AbortController();
  void call<Schema['SupplierMoneyDetail']>('/documents/'+oldAllocation.advance.document_id,session,abort.signal).then(d=>{
   if(abort.signal.aborted||changedByUser.current)return;
   if(d.summary.kind!=='direct_goods_advance'||d.summary.document_id!==oldAllocation.advance.document_id||d.summary.event_id!==oldAllocation.advance.version_id||d.summary.revision!==oldAllocation.advance.revision)throw Error('Sumber DP telah berubah. Pilih kembali sumber yang tersedia.');
   setSupplier(d.summary.supplier);
  }).catch(e=>{if(!abort.signal.aborted){if(accessChanged(e)){setAccessHold(true);onAccessLost();}else setError(e instanceof Error?e.message:'Sumber DP belum dapat dimuat.');}});
  return()=>abort.abort();
 },[]);
 const selectedPaid=paid?.data as PaidPick|undefined,selectedInvoice=invoice?.data as InvoicePick|undefined;
 const command=useMemo<Command|null>(()=>{
  if(changedScope||accessHold||uncertain||!session.capabilities.write||!supplier||!amount||!v.date||!v.reference.trim())return null;
  const common={...ids,company_id:session.company_id,action:'create' as const,revision:0 as const,reason:old?.reason??''};
  if(advanceMode){if(!cash||!defaultReady||!profile)return null;return {...common,kind:'direct_goods_advance',input:{supplier_id:supplier.value,date:v.date,amount_minor:amount,cash_account:cash.value,reference:v.reference.trim(),default_revision:profile.revision}};}
  if(!selectedPaid||!selectedInvoice||selectedInvoice.source.scope!=='direct_goods'||exceeds(amount,selectedPaid.remaining_minor)||exceeds(amount,selectedInvoice.remaining_minor))return null;
  const a=selectedPaid.source;
  return {...common,kind:'direct_goods_allocation',input:{advance:{document_id:a.document_id,version_id:a.version_id,revision:a.revision},invoice:{...selectedInvoice.source,scope:'direct_goods'},date:v.date,amount_minor:amount,reference:v.reference.trim()}};
 },[JSON.stringify(v),kind,supplier,cash,paid,invoice,defaultReady,profile,amount,ids,session.company_id,session.capabilities.write,changedScope,accessHold,uncertain]);
 const key=JSON.stringify(command);const [preview,setPreview]=useState<{key:string;value:Schema['DirectGoodsMoneyPreview']}|null>(null),[checking,setChecking]=useState(false),[previewError,setPreviewError]=useState(''),[attempt,setAttempt]=useState(0);
 const lock=useRef(false),done=useRef(false);const guard=useDocumentGuard(form.formState.isDirty||dirty,busy,uncertain);
 const current=useRef({key,scope:scope(session).join(':'),fingerprint:preview?.value.fingerprint,allowed:false});
 current.current={key,scope:scope(session).join(':'),fingerprint:preview?.value.fingerprint,allowed:!changedScope&&!accessHold&&!uncertain&&!checking&&session.capabilities.write};
 useEffect(()=>{setPreview(null);setPreviewError('');setFields([]);if(!command)return;
  const abort=new AbortController();const timer=setTimeout(()=>{setChecking(true);
   void call<Schema['DirectGoodsMoneyPreview']>('/preview',session,abort.signal,command).then(value=>{
    if(abort.signal.aborted)return;
    if(value.kind!==command.kind||value.action!=='create'||!/^[0-9a-f]{64}$/.test(value.fingerprint)||!Array.isArray(value.journal)||!Array.isArray(value.advance_effects)||!Array.isArray(value.invoice_effects)||!Array.isArray(value.cash_effects))throw Error('Respons dampak belum dapat diverifikasi.');
    setPreview({key,value});
   }).catch(e=>{if(abort.signal.aborted)return;if(accessChanged(e)){setAccessHold(true);onAccessLost();}else{setPreviewError(e instanceof Error?e.message:'Dampak belum dapat dimuat.');if(e instanceof ApiError)setFields(e.detail.fields);}}).finally(()=>{if(!abort.signal.aborted)setChecking(false);});
  },300);
  return()=>{clearTimeout(timer);abort.abort();setChecking(false);};
 },[key,attempt]);
 const load=useCallback((which:'suppliers'|'accounts'|'paid'|'invoices'):LoadChoices=>async(q,page,signal)=>{
  const params=new URLSearchParams({q,page:String(page),per_page:'20'});
  try{
   if(which==='paid'||which==='invoices'){if(!supplier)return {items:[],page,more:false};params.set('supplier_id',supplier.value);}
   if(which==='paid'){const r=await call<Schema['DirectGoodsPaidAdvancePage']>('/direct-goods-advances?'+params,session,signal);return {page:r.pagination.page,more:r.pagination.more,items:r.items.map(paidChoice)};}
   if(which==='invoices'){const r=await call<Schema['InvoicePage']>('/invoices?'+params,session,signal);return {page:r.pagination.page,more:r.pagination.more,items:r.items.filter(x=>x.source.scope==='direct_goods').map(invoiceChoice)};}
   const r=await call<Schema['ChoicePage']>('/'+which+'?'+params,session,signal);return {items:r.items,page:r.pagination.page,more:r.pagination.more};
  }catch(e){if(accessChanged(e)){setAccessHold(true);onAccessLost();throw new ChoiceAccessChanged();}throw e;}
 },[session.actor_id,session.company_id,supplier?.value,onAccessLost]);
 const change=(setter:(x:Choice|null)=>void)=>(x:Choice|null)=>{changedByUser.current=true;setDirty(true);setter(x);};
 const changeSupplier=(x:Choice|null)=>{changedByUser.current=true;setDirty(true);if(x?.value!==supplier?.value){setPaid(null);setInvoice(null);}setSupplier(x);};
 const submit=form.handleSubmit(async()=>{
  const latest=current.current;if(lock.current||done.current||!latest.allowed||latest.key!==key||latest.scope!==scope(session).join(':')||latest.fingerprint!==preview?.value.fingerprint||!command||!preview||preview.key!==key)return;
  lock.current=true;setBusy(true);setError('');setFields([]);let sent=false,unknown=false,saved:Pending|undefined,ack:Schema['PurchaseApplied']|undefined;
  try{
   const exact={...command,fingerprint:preview.value.fingerprint} as WriteCommand;
   saved=remember(session,exact,{label:preview.value.supplier.label,date:exact.input.date,amount_minor:exact.input.amount_minor,reference:exact.input.reference});
   sent=true;const result=await call<Schema['PurchaseApplied']>('/commands',session,undefined,exact,true);
   if(!result||result.document_id!==exact.document_id||result.event_id!==exact.event_id||result.revision!==1||typeof result.replayed!=='boolean'||!result.number)throw new ApiError({code:'write_unknown',message:'Hasil Simpan belum dapat dicocokkan. Periksa permintaan yang sama.',fields:[],request_id:exact.request_id},503);
   ack=result;
  }catch(e){if(sent&&e instanceof ApiError&&e.detail.code==='write_unknown'){unknown=true;setUncertain(true);onUncertain(saved!);setError(e.message);}else{forget(session);if(accessChanged(e)){setAccessHold(true);onAccessLost();}else{setError(e instanceof Error?e.message:'Transaksi belum disimpan.');if(e instanceof ApiError)setFields(e.detail.fields);setPreview(null);setAttempt(x=>x+1);}}}
  finally{if(!unknown){setBusy(false);lock.current=false;}}
  if(ack){done.current=true;lock.current=true;guard.release();forget(session);onApplied(ack);}
 });
 const held=busy||uncertain||changedScope||accessHold;
 return <form onSubmit={submit} className="receiving-section supplier-money-form" aria-busy={busy}><fieldset disabled={held} style={{border:0,padding:0,margin:0,minWidth:0}}>
 <div className="receiving-heading"><div><h2>{advanceMode?'Catat uang muka pemasok':'Alokasikan uang muka ke tagihan'}</h2><p>{advanceMode?'Uang muka dicatat saat dibayar kepada pemasok.':'Pakai DP yang sudah dibayar. Alokasi ini tidak mengeluarkan kas lagi.'}</p></div></div>
 {(accessHold||changedScope)&&<p role="alert">Akses atau perusahaan berubah. Buka kembali halaman.</p>}{initialPending&&'invalid'in initialPending&&<p role="alert">{initialPending.message}</p>}
 {error&&<p role="alert">{error}</p>}
 {advanceMode&&(!defaults.data?<p role="status">{defaults.error?'Pengaturan Pembelian belum dapat dimuat.':'Memuat pengaturan Pembelian…'}</p>:!defaultReady?<p role="alert">Pengaturan akun Pembelian belum lengkap atau tidak berlaku. Administrator perlu melengkapinya sebelum DP dapat dicatat.</p>:<p>Akun uang muka: <strong>{profile!.advance_account.label}</strong>. Akun mengikuti pengaturan perusahaan.</p>)}
 <SearchSelect label="Pemasok" scope={scope(session).join(':')+':direct-supplier'} value={supplier} load={load('suppliers')} onChange={changeSupplier} required disabled={held} onAccessChanged={onAccessLost}/>
 {!advanceMode&&<><SearchSelect label="DP yang sudah dibayar" scope={scope(session).join(':')+':direct-paid:'+supplier?.value} value={paid} load={load('paid')} onChange={change(setPaid)} required disabled={held||!supplier} onAccessChanged={onAccessLost}/><SearchSelect label="Tagihan pembelian" scope={scope(session).join(':')+':direct-invoice:'+supplier?.value} value={invoice} load={load('invoices')} onChange={change(setInvoice)} required disabled={held||!supplier} onAccessChanged={onAccessLost}/></>}
 <div className="field-grid"><DateField label="Tanggal" value={v.date} max={session.today} onChange={value=>form.setValue('date',value,{shouldDirty:true})}/><label>Jumlah (Rp)<input inputMode="decimal" autoComplete="off" {...form.register('amount',{required:true,validate:x=>!!minor(x)})}/></label>
 {advanceMode&&<SearchSelect label="Rekening pembayaran" scope={scope(session).join(':')+':direct-cash'} value={cash} load={load('accounts')} onChange={change(setCash)} required disabled={held} onAccessChanged={onAccessLost}/>}
 <label>Referensi<input maxLength={240} {...form.register('reference',{required:true,maxLength:240})}/></label></div>
 {fields.map((x,i)=><p role="alert" key={i}>{x.message}</p>)}
 {checking?<p role="status">Menghitung dampak…</p>:previewError?<section><p role="alert">{previewError}</p><button type="button" onClick={()=>setAttempt(x=>x+1)}>Hitung lagi</button></section>:preview?.key===key?<Impact value={preview.value}/>:<p>Lengkapi isian untuk melihat dampak sebelum Simpan.</p>}
 <div className="receiving-actions"><button className="btn btn-primary" disabled={held||done.current||checking||!command||!preview||preview.key!==key||!session.capabilities.write}>{done.current?'Sudah disimpan':busy?'Menyimpan…':advanceMode?'Simpan DP':'Simpan Alokasi'}</button><button type="button" className="btn btn-outline-secondary" disabled={held} onClick={()=>{if(guard.cancel())onCancel();}}>Batal</button></div></fieldset></form>;
}
