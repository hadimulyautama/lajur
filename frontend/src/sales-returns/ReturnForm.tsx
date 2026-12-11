import {useCallback,useEffect,useMemo,useRef,useState} from 'react';
import {useForm} from 'react-hook-form';
import {SearchSelect,ChoiceAccessChanged,type Choice,type LoadChoices} from '../components/SearchSelect';
import {useDocumentGuard} from '../components/useDocumentGuard';
import {quantity} from '../receiving/api';
import {ApiError,accessChanged,call,date,remember,forget,acknowledge,scope,type Command,type Pending,type Schema,type Session} from './api';
import {SalesReturnImpact} from './Impact';
type Values={returned_on:string;quantity:string;reason:string;fiscal_reference:string;fiscal_on:string;fiscal_confirmed:boolean};
type Props={session:Session;source:Schema['SalesReturnSource'];stored?:Schema['SalesReturnStored'];preset?:Schema['SalesReturnStored'];action?:'update'|'delete';onCancel:()=>void;onAccessLost:()=>void;onUncertain:(pending:Pending)=>void;onApplied:(ack:Schema['SalesReturnApplied'])=>void};
export function ReturnForm({session,source,stored,preset,action,onCancel,onAccessLost,onUncertain,onApplied}:Props){
 const deleting=action==='delete';const old=stored?.input;const evidence=old?.fiscal_evidence;
 const form=useForm<Values>({mode:'onChange',defaultValues:{returned_on:old?.returned_on??session.today,quantity:old?.items[0]?.quantity??preset?.input.items[0]?.quantity??'',reason:'',fiscal_reference:evidence?.reference??'',fiscal_on:evidence?.document_on??'',fiscal_confirmed:false}});
 const values=form.watch();
 const[ids]=useState(()=>({request_id:crypto.randomUUID(),document_id:stored?.summary.document_id??crypto.randomUUID()}));
 const[warehouse,setWarehouse]=useState<Choice|null>(stored?.destination_warehouse??preset?.destination_warehouse??source.warehouse);
 const[choiceDirty,setChoiceDirty]=useState(false),[busy,setBusy]=useState(false),[uncertain,setUncertain]=useState(false),[saveError,setSaveError]=useState('');
 const[preview,setPreview]=useState<{key:string;value:Schema['SalesReturnPreview']}|null>(null),[previewError,setPreviewError]=useState(''),[checking,setChecking]=useState(false),[attempt,setAttempt]=useState(0);
 const lock=useRef(false),completed=useRef(false),mounted=useRef(true),currentScope=useRef('');
 currentScope.current=scope(session).join(':');
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
 const guard=useDocumentGuard(form.formState.isDirty||choiceDirty,busy,uncertain);
 const command=useMemo<Command|null>(()=>{
  const amount=quantity(values.quantity);const reason=values.reason.trim();
  if(!warehouse||!amount||!reason||!values.returned_on||!source.current_capacity?.can_create)return null;
  const input=deleting?old!:{returned_on:values.returned_on,items:[{source_id:source.item.source_id,quantity:amount,destination_warehouse_id:warehouse.value}],fiscal_evidence:source.fiscal_evidence_required?{reference:values.fiscal_reference.trim(),document_on:values.fiscal_on,confirmed:values.fiscal_confirmed}:null};
  if(!deleting&&source.fiscal_evidence_required&&(!values.fiscal_confirmed||!values.fiscal_reference.trim()||!values.fiscal_on))return null;
  return {...ids,company_id:session.company_id,revision:stored?.summary.revision??0,action:action??'create',source:stored?.source??source.summary.source,reason,input};
 },[JSON.stringify(values),warehouse,source,old,stored,action,deleting,ids,session.company_id]);
 const key=JSON.stringify(command);
 useEffect(()=>{
  setPreview(null);setPreviewError('');if(!command||uncertain||!session.capabilities.write)return;
  const abort=new AbortController();const timer=setTimeout(()=>{setChecking(true);void call<Schema['SalesReturnPreview']>('/preview',session,abort.signal,command).then(value=>{if(!abort.signal.aborted)setPreview({key,value});}).catch(e=>{if(abort.signal.aborted)return;if(accessChanged(e))onAccessLost();else setPreviewError(e instanceof Error?e.message:'Dampak belum dapat dimuat.');}).finally(()=>{if(!abort.signal.aborted)setChecking(false);});},300);
  return()=>{clearTimeout(timer);abort.abort();setChecking(false);};
 },[key,attempt,uncertain,session.capabilities.write]);
 const loadWarehouses=useCallback<LoadChoices>(async(q,page,signal)=>{try{
  const r=await call<Schema['ChoicePage']>('/choices?'+new URLSearchParams({q,page:String(page),per_page:'20'}),session,signal);
  return {items:r.items,page:r.pagination.page,more:r.pagination.more};
 }catch(e){if(accessChanged(e)){onAccessLost();throw new ChoiceAccessChanged();}throw e;}},[session.actor_id,session.company_id]);
 const cancel=()=>{if(guard.cancel())onCancel();};
 const submit=form.handleSubmit(async()=>{
  if(lock.current||completed.current||!command||!preview||preview.key!==key||uncertain||!session.capabilities.write)return;
  const submittingScope=scope(session).join(':');const current=()=>mounted.current&&currentScope.current===submittingScope;
  lock.current=true;setBusy(true);setSaveError('');let sent=false;let saved:Pending|undefined;let ack:Schema['SalesReturnApplied']|undefined;
  try{
   const exact={...command,fingerprint:preview.value.fingerprint};saved=remember(session,exact);
   sent=true;const response=await call<Schema['SalesReturnApplied']>('/commands',session,undefined,exact,true);
   ack=acknowledge(session,saved,response);
  }catch(e){
   if(!current())return; // Keep unknown intent in its original scope; no stale UI callbacks.
   // Any sent response without a matching ACK is held. In particular, a 404,
   // timeout or generic 5xx never proves that the transaction was not committed.
   const definitive=sent&&e instanceof ApiError&&e.status>=400&&e.status<500&&['invalid','conflict','forbidden','validation'].includes(e.detail.code)&&e.detail.request_id===saved?.request_id;
   if(sent&&!definitive){setUncertain(true);onUncertain(saved!);setSaveError(e instanceof Error?e.message:'Hasil Simpan belum pasti.');}
   else if(!sent||forget(session)){
    if(accessChanged(e))onAccessLost();else setSaveError(e instanceof Error?e.message:'Transaksi belum disimpan. Isian tetap.');
    setPreview(null);setAttempt(v=>v+1);lock.current=false;setBusy(false);
   }else{setUncertain(true);onUncertain(saved!);}
  }
  if(ack&&current()){completed.current=true;guard.release();onApplied(ack);}
 });
 return <form className="receiving-section sales-return-form" onSubmit={submit} aria-busy={busy}>
   <div className="receiving-heading"><div><h2>{deleting?'Hapus':action?'Ubah':'Tambah'} Retur Pengiriman</h2><p>{stored?.summary.number&&<>{stored.summary.number} · </>}{source.summary.number} · {source.summary.customer.label}</p></div><button type="button" className="btn btn-outline-secondary" disabled={busy||uncertain} onClick={cancel}>← Kembali</button></div>
  <fieldset disabled={busy||uncertain||!session.capabilities.write} style={{border:0,padding:0,minWidth:0}}>
   {saveError&&<p role="alert" className="receiving-error">{saveError}</p>}
   {!source.current_capacity?.can_create&&<p role="alert">{source.hold_reason??'Pengiriman ini belum dapat diretur.'}</p>}
   <dl className="receiving-facts"><div><dt>Barang</dt><dd>{source.item.label}</dd></div><div><dt>Jumlah dikirim</dt><dd>{source.item.delivered_quantity} {source.item.unit}</dd></div><div><dt>Dapat diretur</dt><dd>{source.current_capacity?source.current_capacity.quantity_available+' '+source.item.unit:'Belum dapat ditentukan'}</dd></div></dl>
   <p className="receiving-note">{deleting?'Hapus membalik gerakan retur pada tanggal asal. Pengurangan stok ditunjukkan pada pratinjau.':<>Kondisi barang: <strong>layak jual</strong>. {action?'Jumlah lama diganti dengan jumlah koreksi; perubahan stok mengikuti selisih pada pratinjau.':'Barang akan kembali ke persediaan gudang tujuan.'} Barang rusak atau karantina belum didukung pada alur ini.</>}</p>
   {deleting?<p>Tanggal retur asal: <strong>{date(old?.returned_on??values.returned_on)}</strong>. Pengiriman dan jurnal asal tetap tersimpan; tidak ada refund kas.</p>:<div className="field-grid">
    <label>Tanggal retur{action?' asal':''}<input type="date" min={source.summary.date} max={session.today} readOnly={!!action} {...form.register('returned_on',{required:true})}/></label>
    <label>Jumlah kembali ({source.item.unit})<input inputMode="decimal" autoComplete="off" {...form.register('quantity',{required:true,validate:v=>!!quantity(v)||'Masukkan jumlah lebih dari nol, maksimal enam desimal.'})} aria-invalid={!!form.formState.errors.quantity} aria-describedby="return-quantity-error"/>{form.formState.errors.quantity&&<span role="alert" id="return-quantity-error">{form.formState.errors.quantity.message}</span>}</label>
    <SearchSelect label="Gudang tujuan" value={warehouse} onChange={v=>{setWarehouse(v);setChoiceDirty(true);}} load={loadWarehouses} scope={scope(session).join(':')+':return-warehouse'} required onAccessChanged={onAccessLost}/>
   </div>}
   {source.fiscal_evidence_required&&!deleting&&<fieldset className="receiving-section"><legend>Dokumen retur pajak</legend><div className="field-grid"><label>Referensi dokumen<input {...form.register('fiscal_reference',{required:true,maxLength:160})}/></label><label>Tanggal dokumen<input type="date" {...form.register('fiscal_on',{required:true})}/></label></div><label><input type="checkbox" {...form.register('fiscal_confirmed',{required:true})}/> Dokumen retur pajak telah diperiksa</label></fieldset>}
   <label>Alasan {deleting?'hapus':action?'koreksi':'retur'}<textarea rows={3} {...form.register('reason',{required:true,validate:v=>Array.from(v.trim()).length<=1000||'Maksimal 1.000 karakter.'})} aria-invalid={!!form.formState.errors.reason}/>{form.formState.errors.reason&&<span role="alert">{form.formState.errors.reason.message}</span>}</label>
   <div aria-live="polite">{checking?<p role="status">Menghitung dampak…</p>:previewError?<><p role="alert">{previewError}</p><button type="button" className="btn btn-outline-secondary" onClick={()=>setAttempt(v=>v+1)}>Hitung lagi</button></>:preview?.key===key?<SalesReturnImpact value={preview.value}/>:<p>Lengkapi isian untuk melihat dampak sebelum Simpan.</p>}</div>
  </fieldset>
   <div className="receiving-actions"><button className={'btn btn-'+(deleting?'danger':'primary')} disabled={!session.capabilities.write||completed.current||busy||uncertain||checking||!command||!preview||preview.key!==key}>{completed.current?'Sudah disimpan':uncertain?'Hasil Simpan belum pasti':busy?'Menyimpan…':deleting?'Hapus Retur':action?'Simpan Perubahan':'Simpan Retur'}</button><button type="button" className="btn btn-outline-secondary" disabled={busy||uncertain} onClick={cancel}>Batal</button></div>
 </form>;
}
