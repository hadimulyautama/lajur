import {useCallback,useEffect,useMemo,useRef,useState} from 'react';
import {useForm} from 'react-hook-form';
import {DateField} from '../components/DateField';
import {SearchSelect,ChoiceAccessChanged,type Choice,type LoadChoices} from '../components/SearchSelect';
import {useDocumentGuard} from '../components/useDocumentGuard';
import type {Preset} from './usePreset';
import {SupplierMoneyImpact} from './Impact';
import {ApiError,accessChanged,call,forget,pending,priceInput,priceMinor,remember,rupiah,scope,type Schema,type Session,type Command,type WriteCommand,type Pending,type LegacyPending} from './api';

type Values={date:string;amount:string;reference:string;reason:string};
type Allocation={source:Schema['InvoiceSource'];number:string;amount:string;availableMinor?:string};
type Props={session:Session;kind:Schema['MoneyKind'];draft?:LegacyPending;stored?:Schema['LegacySupplierMoneyDetail'];action?:'update'|'delete';onApplied:(ack:Schema['PurchaseApplied'])=>void;onUncertain:(pending:Pending)=>void;onAccessLost:()=>void;onCancel:()=>void;preset?:Preset};
const maximum=100000000000000n;
function minor(raw:string){const n=priceMinor(raw);return n&&BigInt(n)<=maximum?n:null;}
function inputRefund(input:Schema['MoneyInput']|undefined):Schema['RefundInput']|undefined {return input&&'source'in input?input:undefined;}
function inputPayment(input:Schema['MoneyInput']|undefined):Schema['PaymentInput']|undefined {return input&&'allocations'in input?input:undefined;}
const advanceChoice=(v:Schema['Advance']):Choice=>({value:v.source.scope+':'+v.source.advance_event_id,label:v.number,description:v.supplier.label+' · Sisa '+rupiah(v.remaining_minor),disabled:v.remaining_minor==='0',data:v});
const sourceKey=(source:Schema['InvoiceSource'])=>source.document_id;

/** Candidate form. All posted source balances and account effects come from the
 * server preview and are rechecked by the canonical writer under locks. */
export function SupplierMoneyForm({session,kind,stored:latestStored,action,draft,onApplied,onUncertain,onAccessLost,onCancel,preset}:Props){
 const [stored]=useState(()=>latestStored);
 const [staleDocument,setStaleDocument]=useState(false);
 const deleting=action==='delete',editing=!!action,single=kind==='single_payment';
 const actionBlocked=action&&latestStored&&!latestStored.actions[action].allowed;
 const restored=draft&&draft.command.kind===kind&&draft.command.action===(action??'create')&&draft.command.document_id===(stored?.summary.document_id??draft.command.document_id)?draft:undefined;
 const versionChanged=editing&&(!stored||!latestStored||stored.summary.document_id!==latestStored.summary.document_id||stored.summary.revision!==latestStored.summary.revision||stored.summary.status!==latestStored.summary.status||stored.summary.kind!==latestStored.summary.kind||!!restored&&restored.command.revision!==stored.summary.revision);
 const documentChanged=staleDocument||versionChanged;
 useEffect(()=>{if(versionChanged)setStaleDocument(true);},[versionChanged]);
 const old=restored?.command.input??stored?.input,oldRefund=inputRefund(old),oldPayment=inputPayment(old);
 const [ids]=useState(()=>({request_id:crypto.randomUUID(),event_id:crypto.randomUUID(),document_id:stored?.summary.document_id??crypto.randomUUID()}));
 const initialScope=useRef(scope(session).join(':'));const changedScope=initialScope.current!==scope(session).join(':');
 const [accessHold,setAccessHold]=useState(false);const notified=useRef(false);
 useEffect(()=>{if(changedScope){setAccessHold(true);if(!notified.current){notified.current=true;onAccessLost();}}},[changedScope,onAccessLost]);
 const [initialPending]=useState(()=>pending(session));
 const [busy,setBusy]=useState(false),[uncertain,setUncertain]=useState(!!initialPending),[choiceDirty,setChoiceDirty]=useState(false);
 const [error,setError]=useState(initialPending&&'invalid'in initialPending?initialPending.message:'');
 const [fields,setFields]=useState<Schema['Error']['fields']>([]);
 const form=useForm<Values>({mode:'onChange',defaultValues:{date:old?.date??session.today,amount:oldRefund?priceInput(oldRefund.amount_minor):'',reference:old?.reference??(kind==='advance_refund'?'Pengembalian sisa DP':'Pembayaran tagihan pemasok'),reason:restored?.command.reason??''}});
 const values=form.watch();
 const [cash,setCash]=useState<Choice|null>(old?{value:old.cash_account,label:stored?.cash_account.label??old.cash_account}:null);
 const [supplier,setSupplier]=useState<Choice|null>(oldPayment?{value:oldPayment.supplier_id,label:stored?.summary.supplier.label??restored?.display.label??oldPayment.supplier_id}:kind==='batch_payment'?preset?.supplier??null:null);
 const committedSupplier=useRef(oldPayment?.supplier_id??supplier?.value??null);
 const [advance,setAdvance]=useState<Choice|null>(oldRefund?{value:oldRefund.source.scope+':'+oldRefund.source.advance_event_id,label:'DP sumber tersimpan',data:{source:oldRefund.source}}:preset?.advance?advanceChoice(preset.advance):null);
 const [invoicePick,setInvoicePick]=useState<Choice|null>(null);
 const [allocations,setAllocations]=useState<Allocation[]>(()=>oldPayment?.allocations.map((v,i)=>({source:v.source,number:single?stored?.sources[i]?.number??'Tagihan tersimpan '+(i+1):'Tagihan tersimpan '+(i+1),amount:priceInput(v.amount_minor)}))??(kind==='batch_payment'&&preset?.invoice&&preset.invoice.remaining_minor!=='0'?[{source:preset.invoice.source,number:preset.invoice.number,amount:priceInput(preset.invoice.remaining_minor),availableMinor:preset.invoice.remaining_minor}]:[]));
 const [pickerError,setPickerError]=useState('');
 useEffect(()=>{if(!invoicePick)return;const invoice=invoicePick.data as Schema['Invoice']|undefined;
  if(invoice){if(allocations.some(v=>sourceKey(v.source)===sourceKey(invoice.source)))setPickerError('Tagihan ini sudah dipilih. Ubah jumlah pada baris yang ada.');else if(allocations.length>=100)setPickerError('Maksimal 100 tagihan dalam satu pembayaran.');else{setPickerError('');setChoiceDirty(true);setAllocations([...allocations,{source:invoice.source,number:invoice.number,amount:priceInput(invoice.remaining_minor),availableMinor:invoice.remaining_minor}]);}}
  setInvoicePick(null);
 },[invoicePick]);
 const [preview,setPreview]=useState<{key:string;value:Schema['SupplierMoneyPreview']}|null>(null),[checking,setChecking]=useState(false),[previewError,setPreviewError]=useState(''),[attempt,setAttempt]=useState(0);
 const lock=useRef(false),completed=useRef(false);
 const guard=useDocumentGuard(form.formState.isDirty||choiceDirty,busy,uncertain);
 useEffect(()=>{if(initialPending&&!('invalid'in initialPending))onUncertain(initialPending);},[]);
 const total=useMemo(()=>{if(!allocations.length)return null;let n=0n;for(const row of allocations){const a=minor(row.amount);if(!a||BigInt(a)<=0n)return null;n+=BigInt(a);if(n>maximum)return null;}return n.toString();},[allocations]);
 const command=useMemo<Command|null>(()=>{
  if(accessHold||changedScope||documentChanged||uncertain||actionBlocked||stored&&stored.summary.kind!==kind||editing&&!stored||editing&&!values.reason.trim())return null;
  const base={...ids,company_id:session.company_id,revision:stored?.summary.revision??0,reason:values.reason.trim()};
  if(deleting)return {...base,kind,action:'delete',input:null};
  if(!cash||!values.date||!single&&!values.reference.trim())return null;
  const common={date:values.date,cash_account:cash.value,reference:values.reference.trim()};
  if(kind==='advance_refund'){
   const source=(advance?.data as {source?:Schema['AdvanceSource']}|undefined)?.source;const amount=minor(values.amount);
   if(!source||!amount||BigInt(amount)<=0n)return null;
   return {...base,kind:'advance_refund',action:action??'create',input:{...common,source,amount_minor:amount}};
  }
  if(!supplier||!total||allocations.length>100||new Set(allocations.map(v=>sourceKey(v.source))).size!==allocations.length)return null;
  if(allocations.some(v=>v.availableMinor!==undefined&&BigInt(minor(v.amount)??'0')>BigInt(v.availableMinor)))return null;
  if(single){if(action!=='update'||allocations.length!==1)return null;return {...base,kind:'single_payment',action:'update',input:{...common,supplier_id:supplier.value,amount_minor:total,allocations:allocations.map(v=>({source:v.source,amount_minor:minor(v.amount)!}))}};}
  return {...base,kind:'batch_payment',action:action??'create',input:{...common,supplier_id:supplier.value,amount_minor:total,allocations:allocations.map(v=>({source:v.source,amount_minor:minor(v.amount)!}))}};
 },[JSON.stringify(values),allocations,total,cash,supplier,advance,ids,session.company_id,stored,kind,action,deleting,editing,accessHold,changedScope,documentChanged,uncertain,actionBlocked]);
 const key=JSON.stringify(command);
 const dispatchGuard=useRef({key,scope:scope(session).join(':'),allowed:false,fingerprint:preview?.value.fingerprint});
 dispatchGuard.current={key,scope:scope(session).join(':'),allowed:!documentChanged&&!changedScope&&!accessHold&&!actionBlocked&&!uncertain&&!checking&&session.capabilities.write,fingerprint:preview?.value.fingerprint};
 useEffect(()=>{setPreview(null);setPreviewError('');setFields([]);if(!command||!session.capabilities.write)return;
  const abort=new AbortController();const timer=setTimeout(()=>{setChecking(true);void call<Schema['SupplierMoneyPreview']>('/preview',session,abort.signal,command).then(value=>{if(!abort.signal.aborted){if(value.kind!==command.kind||value.action!==command.action||typeof value.fingerprint!=='string'||!/^([0-9a-f]{64})$/.test(value.fingerprint)||!Array.isArray(value.invoice_effects)||!Array.isArray(value.advance_effects))throw new Error('Respons dampak tidak sesuai. Tidak ada pengiriman baru.');setPreview({key,value});if(value.invoice_effects.length)setAllocations(rows=>rows.map(row=>{const effect=value.invoice_effects.find(v=>v.source.document_id===row.source.document_id);return effect&&effect.number!==row.number?{...row,number:effect.number}:row;}));if(value.advance_effects.length)setAdvance(current=>{if(!current)return current;const source=(current.data as {source?:Schema['AdvanceSource']}|undefined)?.source;const effect=value.advance_effects.find(v=>v.source.advance_event_id===source?.advance_event_id&&v.source.scope===source?.scope);return effect&&effect.number!==current.label?{...current,label:effect.number}:current;});}}).catch(e=>{if(abort.signal.aborted)return;setPreview(null);if(accessChanged(e)){setAccessHold(true);onAccessLost();}else{setPreviewError(e instanceof Error?e.message:'Dampak belum dapat dihitung.');if(e instanceof ApiError)setFields(e.detail.fields);}}).finally(()=>{if(!abort.signal.aborted)setChecking(false);});},300);
  return()=>{clearTimeout(timer);abort.abort();setChecking(false);};
 },[key,attempt,session.capabilities.write]);
 const load=useCallback((which:'advances'|'accounts'|'suppliers'|'invoices'):LoadChoices=>async(q,page,signal)=>{
  try{const params=new URLSearchParams({q,page:String(page),per_page:'20'});if(which==='invoices'){if(!supplier)return {items:[],page,more:false};params.set('supplier_id',supplier.value);}
   if(which==='advances'){if(preset?.supplierId)params.set('supplier_id',preset.supplierId);const r=await call<Schema['AdvancePage']>('/advances?'+params,session,signal);return {page:r.pagination.page,more:r.pagination.more,items:r.items.filter(v=>!preset?.owner||v.source.owner_document_id===preset.owner).map(advanceChoice)};}
   if(which==='invoices'){const r=await call<Schema['InvoicePage']>('/invoices?'+params,session,signal);return {page:r.pagination.page,more:r.pagination.more,items:r.items.map(v=>({value:sourceKey(v.source),label:v.number,description:'Sisa '+rupiah(v.remaining_minor),disabled:v.remaining_minor==='0'||allocations.some(a=>sourceKey(a.source)===sourceKey(v.source)),data:v}))};}
   const r=await call<Schema['ChoicePage']>('/'+which+'?'+params,session,signal);return {items:r.items,page:r.pagination.page,more:r.pagination.more};
  }catch(e){if(accessChanged(e)){setAccessHold(true);onAccessLost();throw new ChoiceAccessChanged();}throw e;}
 },[session.actor_id,session.company_id,supplier,allocations,onAccessLost,preset]);
 const change=(setter:(v:Choice|null)=>void)=>(v:Choice|null)=>{setter(v);setChoiceDirty(true);};
 const changeSupplier=(v:Choice|null)=>{setSupplier(v);setChoiceDirty(true);if(v&&v.value!==committedSupplier.current){committedSupplier.current=v.value;setAllocations([]);setInvoicePick(null);setPickerError('');}};
 const cancel=()=>{if(guard.cancel())onCancel();};
 const submit=form.handleSubmit(async()=>{
  const latest=dispatchGuard.current;if(!latest.allowed||latest.key!==key||latest.scope!==scope(session).join(':')||latest.fingerprint!==preview?.value.fingerprint)return;
  if(lock.current||completed.current||!command||!preview||preview.key!==key||checking||uncertain||changedScope||accessHold||documentChanged||!session.capabilities.write)return;
  lock.current=true;setBusy(true);setError('');setFields([]);let sent=false,unknown=false,saved:Pending|undefined,ack:Schema['PurchaseApplied']|undefined;
  try{const exact={...command,fingerprint:preview.value.fingerprint} as WriteCommand;
   saved=remember(session,exact,{label:stored?.summary.number??preview.value.supplier.label,date:exact.input?.date??stored!.input.date,amount_minor:exact.input?.amount_minor??stored!.input.amount_minor,reference:exact.input?.reference??stored!.input.reference});
   sent=true;const result=await call<Schema['PurchaseApplied']>('/commands',session,undefined,exact,true);
   if(!result||result.document_id!==exact.document_id||result.event_id!==exact.event_id||!Number.isInteger(result.revision)||result.revision!==exact.revision+1||typeof result.replayed!=='boolean'||typeof result.number!=='string'||!result.number)throw new ApiError({code:'write_unknown',message:'Hasil Simpan belum dapat dicocokkan. Periksa permintaan yang sama sebelum melanjutkan.',fields:[],request_id:exact.request_id},503);
   ack=result;
  }catch(e){if(sent&&e instanceof ApiError&&e.detail.code==='write_unknown'){unknown=true;setUncertain(true);setError(e.message);onUncertain(saved!);}else{forget(session);if(accessChanged(e)){setAccessHold(true);onAccessLost();}else{setError(e instanceof Error?e.message:'Transaksi belum disimpan. Isian tetap.');if(e instanceof ApiError)setFields(e.detail.fields);setPreview(null);setAttempt(v=>v+1);}}}
  finally{if(!unknown){lock.current=false;setBusy(false);}}
  if(ack){completed.current=true;lock.current=true;guard.release();forget(session);onApplied(ack);}
 });
 const rowError=(index:number)=>fields.filter(v=>v.field.startsWith('input.allocations.'+index+'.')).map(v=>v.message).join(' ');
 const held=busy||uncertain||changedScope||accessHold;
 const amountError=values.amount&&!minor(values.amount)?'Masukkan jumlah lebih dari nol, tanpa pemisah ribuan.':'';
 return <form onSubmit={submit} className="receiving-section supplier-money-form" aria-busy={busy}>
  <fieldset disabled={held} style={{border:0,padding:0,margin:0,minWidth:0}}>
   <div className="receiving-heading"><div><h2>{deleting?'Hapus':editing?'Ubah':'Catat'} {kind==='advance_refund'?'pengembalian sisa DP':single?'pembayaran tagihan':'pembayaran beberapa tagihan'}</h2><p>{stored?.summary.number??(kind==='advance_refund'?'Uang benar-benar diterima kembali dari pemasok.':'Satu pemasok, satu rekening, satu pembayaran.')}</p></div></div>
   {(accessHold||changedScope)&&<p className="receiving-error" role="alert">Akses atau perusahaan berubah. Buka kembali halaman sebelum melanjutkan.</p>}
   {documentChanged&&<p className="receiving-error" role="alert">Dokumen sudah berubah sejak formulir dibuka. Isian Anda tetap tersimpan di layar, tetapi Simpan ditahan. Batal lalu buka versi terbaru sebelum mengoreksi.</p>}
   {!session.capabilities.write&&<p role="status">Akun ini tidak dapat menyimpan transaksi.</p>}
   {actionBlocked&&<p role="alert">{stored?.actions[action!].reason??'Tindakan tidak tersedia pada status dokumen ini.'}</p>}
   {error&&<p className="receiving-error" role="alert">{error}</p>}
   {deleting?<p>Hapus membalik catatan ini pada tanggal asal. Transaksi dan jurnal lama tetap tercatat. Jumlah asal: <strong>{stored?rupiah(stored.input.amount_minor):'Belum dimuat'}</strong>.</p>:<>
    {kind==='advance_refund'?<SearchSelect label="DP sumber" scope={scope(session).join(':')+':refund-dp'} value={advance} load={load('advances')} onChange={change(setAdvance)} required disabled={editing||held} onAccessChanged={onAccessLost}/>:<>
     {single?<p>Pemasok: <strong>{supplier?.label}</strong> · tagihan dan tanggal asal tetap.</p>:<>
     <SearchSelect label="Pemasok" scope={scope(session).join(':')+':bulk-supplier'} value={supplier} load={load('suppliers')} onChange={changeSupplier} required disabled={editing||held} onAccessChanged={onAccessLost}/>
     <SearchSelect label="Tambahkan tagihan" scope={scope(session).join(':')+':bulk-invoice:'+supplier?.value} value={invoicePick} load={load('invoices')} onChange={setInvoicePick} disabled={!supplier||held||allocations.length>=100} onAccessChanged={onAccessLost}/>
     </>}
     {pickerError&&<p role="alert">{pickerError}</p>}
     <ul className="receiving-history" aria-label="Tagihan yang dipilih">{allocations.map((row,index)=><li key={sourceKey(row.source)}><strong>{row.number}</strong>{row.availableMinor!==undefined&&<span>Sisa saat dipilih: {rupiah(row.availableMinor)}</span>}<label>Jumlah untuk {row.number}<input inputMode="decimal" autoComplete="off" value={row.amount} aria-invalid={!minor(row.amount)||!!rowError(index)} onChange={e=>{setAllocations(rows=>rows.map((v,i)=>i===index?{...v,amount:e.target.value}:v));setChoiceDirty(true);}}/></label>{!minor(row.amount)&&<span role="alert">Masukkan jumlah lebih dari nol, tanpa pemisah ribuan.</span>}{row.availableMinor!==undefined&&minor(row.amount)&&BigInt(minor(row.amount)!)>BigInt(row.availableMinor)&&<span role="alert">Jumlah melebihi sisa tagihan ini.</span>}{rowError(index)&&<span role="alert">{rowError(index)}</span>}{!single&&<button className="btn btn-outline-secondary" type="button" onClick={()=>{setAllocations(rows=>rows.filter((_,i)=>i!==index));setChoiceDirty(true);}}>Keluarkan {row.number}</button>}</li>)}</ul>
     {!allocations.length&&<p role="status">Belum ada tagihan dipilih. Pilihan tetap tersimpan saat mencari tagihan berikutnya.</p>}
     <p>Total pembayaran: <strong>{total?rupiah(total):'Lengkapi jumlah per tagihan'}</strong></p>
    </>}
    <div className="field-grid">
     <DateField label={editing?'Tanggal asal':'Tanggal'} value={values.date} max={session.today} readOnly={editing} onChange={value=>form.setValue('date',value,{shouldDirty:true})}/>
     {kind==='advance_refund'&&<label>Jumlah yang diterima (Rp)<input inputMode="decimal" autoComplete="off" placeholder="Contoh: 8000000" {...form.register('amount',{required:true,validate:v=>!!minor(v)||'Masukkan jumlah lebih dari nol, tanpa pemisah ribuan.'})} aria-invalid={!!amountError}/>{amountError&&<span role="alert">{amountError}</span>}</label>}
     <SearchSelect label={kind==='advance_refund'?'Rekening penerimaan':'Rekening pembayaran'} scope={scope(session).join(':')+':supplier-money-cash'} value={cash} load={load('accounts')} onChange={change(setCash)} required disabled={held} onAccessChanged={onAccessLost}/>
     <label>Referensi<input maxLength={240} {...form.register('reference',{required:!single,maxLength:240})}/></label>
    </div>
   </>}
   {editing&&<label>Alasan {deleting?'hapus':'koreksi'}<textarea maxLength={240} {...form.register('reason',{required:true,maxLength:240})}/></label>}
   {checking?<p role="status">Menghitung dampak…</p>:previewError?<section aria-label="Dampak sebelum Simpan"><p role="alert">{previewError}</p>{fields.filter(v=>!v.field.startsWith('input.allocations.')).map((v,i)=><p key={i}>{v.message}</p>)}<button className="btn btn-outline-secondary" type="button" onClick={()=>setAttempt(v=>v+1)}>Hitung lagi</button></section>:preview?.key===key?<SupplierMoneyImpact preview={preview.value}/>:<p>Lengkapi isian untuk melihat saldo dan dampak sebelum Simpan.</p>}
   <div className="receiving-actions"><button className={'btn btn-'+(deleting?'danger':'primary')} disabled={completed.current||held||checking||!!previewError||!command||!preview||preview.key!==key||!session.capabilities.write}>{completed.current?'Sudah disimpan':busy?'Menyimpan…':deleting?'Hapus':editing?'Simpan Perubahan':kind==='advance_refund'?'Simpan Refund':'Simpan Pembayaran'}</button><button className="btn btn-outline-secondary" type="button" disabled={held} onClick={cancel}>Batal</button></div>
  </fieldset>
 </form>;
}
