import {useEffect,useMemo,useRef,useState} from 'react';
import {useForm} from 'react-hook-form';
import {useBlocker} from 'react-router-dom';
import {DateField} from '../components/DateField';
import {SearchSelect,type Choice,type LoadChoices} from '../components/SearchSelect';
import {ApiError,accessChanged,amount,call,date,forget,isZero,priceInput,priceMinor,quantity,remember,rupiah,scope,type Kind,type Schema,type Session,type Source,type Stored} from './api';

type Values={day:string;due:string;vendor_number:string;account:string;gain_account:string;credit_confirmed:boolean;reference:string;reason:string;amount:string;items:{order_item_id:string;quantity:string}[]};
type Props={session:Session;kind:Kind;source:Source;stored?:Stored;action?:'update'|'delete';
 initial?:Schema['InvoiceInput']|Schema['ReturnInput']|Schema['AssetReturnInput']|Schema['RefundInput'];
 /** The company's own mapping from Pengaturan: a starting point, never a guess. */
 defaultAccount?:Choice;
 /** Why the company mapping could not fill the account. */
 accountNote?:string;
 loadAccounts:LoadChoices;loadGainAccounts?:LoadChoices;
 onCancel:()=>void;onApplied:(result:Schema['PurchaseApplied'])=>void;onUncertain:()=>void;onAccessLost:()=>void};
const names={invoice:'tagihan',return:'retur',refund:'penerimaan refund'};
const errorText=(error:unknown)=>error instanceof Error?error.message:'Periksa isian dan coba lagi.';
/** The calculation itself says when a gain account is needed. */
const needsGain=(error:unknown)=>error instanceof ApiError&&error.detail.fields.some(f=>f?.field==='input.gain_account');
const micros=(v:string)=>{const[a,b='']=v.replace(',','.').split('.');return BigInt(a||'0')*1000000n+BigInt(b.padEnd(6,'0'));};

/** One explicit save. Source facts are read-only; no browser valuation or
 * implicit allocation, refund, stock recognition or document save occurs. */
export function DocumentForm({session,kind,source,stored,initial,action,defaultAccount,accountNote,loadAccounts,loadGainAccounts,onCancel,onApplied,onUncertain,onAccessLost}:Props){
 const original=stored?.input??initial,editing=!!stored,deleting=action==='delete';
 const originalDay=original?(original.kind==='invoice'?original.invoice_on:original.kind==='return'?original.returned_on:original.refunded_on):session.today;
 const originalAccount=original?(original.kind==='invoice'?original.payable_account:original.kind==='return'?original.vendor_credit_account:original.cash_account):defaultAccount?.value??'';
 const [account,setAccount]=useState<Choice|null>(!original&&defaultAccount?defaultAccount:originalAccount?{value:originalAccount,label:originalAccount}:null);
 const assetReturn=kind==='return'&&source.kind==='asset_invoice';
 const originalGain=original?.kind==='return'&&'gain_account'in original&&typeof original.gain_account==='string'?original.gain_account:'';
 const originalCreditConfirmed=original?.kind==='return'&&'credit_confirmed'in original&&original.credit_confirmed==='sesuai_nilai_unit';
 const [gainAccount,setGainAccount]=useState<Choice|null>(originalGain?{value:originalGain,label:originalGain}:null);
 const [ids]=useState(()=>({request_id:crypto.randomUUID(),event_id:crypto.randomUUID(),document_id:stored?.document_id??crypto.randomUUID()}));
 const form=useForm<Values>({defaultValues:{day:originalDay,due:original?.kind==='invoice'?(original.due_on??''):'',vendor_number:original?.kind==='invoice'?original.vendor_number:'',account:originalAccount,gain_account:originalGain,credit_confirmed:originalCreditConfirmed,reference:original?.reference??'',reason:'',amount:original?.kind==='refund'?priceInput(original.amount_minor):'',items:source.items.map(item=>({order_item_id:item.order_item_id,quantity:amount(original&&original.kind!=='refund'?(original.items.find(x=>x.order_item_id===item.order_item_id)?.quantity??''):kind==='invoice'?item.remaining:'')}))},mode:'onChange'});
 const values=form.watch();
 const [preview,setPreview]=useState<{key:string;data:Schema['PurchasePreview']}|null>(null);
 const [gainNeeded,setGainNeeded]=useState(false);
 const [checking,setChecking]=useState(false),[previewError,setPreviewError]=useState(''),[attempt,setAttempt]=useState(0);
 const [busy,setBusy]=useState(false),[uncertain,setUncertain]=useState(false),[saveError,setSaveError]=useState('');
 const lock=useRef(false),complete=useRef(false),leaving=useRef(false);
 const dirty=form.formState.isDirty;
 const expectedSource=kind==='invoice'?'receipt':kind==='return'?'invoice':'return';
 const sourceMatches=(source.kind===expectedSource||kind==='return'&&(source.kind==='direct_invoice'||source.kind==='asset_invoice'))&&(!stored||stored.kind===kind);
 const command=useMemo<Schema['PurchaseCommand']|null>(()=>{
  if(!sourceMatches||editing&&!values.reason.trim())return null;
  const base={...ids,company_id:session.company_id,source:{kind:source.kind,document_id:source.document_id,version_id:source.version_id,revision:source.revision},reason:values.reason.trim(),fingerprint:null,kind};
  if(deleting)return {...base,action:'delete',revision:stored!.revision,input:null} as Schema['PurchaseCommand'];
  if(!values.day||!values.account||assetReturn&&(!values.reference.trim()||!values.credit_confirmed))return null;
  const selected=values.items.filter(x=>x.quantity.trim()&&!isZero(x.quantity));
  if(kind!=='refund'&&(!selected.length||selected.some(x=>{
   const q=quantity(x.quantity),item=source.items.find(i=>i.order_item_id===x.order_item_id);
   return !q||!item||micros(q)>micros(item.remaining)||assetReturn&&q!=='1';
  })))return null;
  const items=selected.map(x=>({order_item_id:x.order_item_id,quantity:quantity(x.quantity)!}));
  let input:Schema['InvoiceInput']|Schema['ReturnInput']|Schema['AssetReturnInput']|Schema['RefundInput'];
  if(kind==='invoice'){
   if(!values.vendor_number.trim()||values.due&&(!/^\d{4}-\d{2}-\d{2}$/.test(values.due)||values.due<values.day))return null;
   input={kind,invoice_on:values.day,due_on:values.due||null,vendor_number:values.vendor_number.trim(),payable_account:values.account,reference:values.reference.trim(),items};
  }else if(kind==='return')input=assetReturn?{kind,returned_on:values.day,vendor_credit_account:values.account,gain_account:values.gain_account,credit_confirmed:'sesuai_nilai_unit',reference:values.reference.trim(),items}:{kind,returned_on:values.day,vendor_credit_account:values.account,reference:values.reference.trim(),items};
  else{const amount=priceMinor(values.amount);if(!amount||BigInt(amount)>100000000000000n)return null;input={kind,refunded_on:values.day,cash_account:values.account,amount_minor:amount,reference:values.reference.trim()};}
  // The matched source/kind and input discriminants above correspond to the
  // generated union. The backend independently verifies that relationship.
  return {...base,action:editing?'update':'create',revision:stored?.revision??0,input} as Schema['PurchaseCommand'];
 },[JSON.stringify(values),sourceMatches,editing,deleting,source.document_id,source.version_id,source.revision,source.kind,expectedSource,assetReturn,kind,ids,session.company_id,stored?.revision]);
 const key=JSON.stringify(command);
 useEffect(()=>{
  setPreview(null);setPreviewError('');
  if(!command||uncertain)return;
  const abort=new AbortController();
  const timer=setTimeout(()=>{setChecking(true);void call<Schema['PurchasePreview']>('/preview',session,abort.signal,command).then(data=>{if(abort.signal.aborted)return;setPreview({key,data});setGainNeeded((data.gain_minor??'0')!=='0');}).catch(error=>{if(abort.signal.aborted)return;setPreviewError(errorText(error));if(needsGain(error))setGainNeeded(true);if(accessChanged(error))onAccessLost();}).finally(()=>{if(!abort.signal.aborted)setChecking(false);});},250);
  return()=>{clearTimeout(timer);abort.abort();setChecking(false);};
 },[key,attempt,uncertain]);
 const blocker=useBlocker(({currentLocation,nextLocation})=>!complete.current&&!leaving.current&&(dirty||busy||uncertain)&&currentLocation.key!==nextLocation.key);
 useEffect(()=>{if(blocker.state!=='blocked')return;if(busy||uncertain){blocker.reset();return;}if(confirm('Tinggalkan isian yang belum disimpan?')){leaving.current=true;blocker.proceed();}else blocker.reset();},[blocker,busy,uncertain]);
 useEffect(()=>{
  const unload=(e:BeforeUnloadEvent)=>{if(!complete.current&&!leaving.current&&(dirty||busy||uncertain)){e.preventDefault();e.returnValue='';}};
  const click=(e:MouseEvent)=>{const a=(e.target as Element)?.closest('a');if(!a||e.defaultPrevented||e.button!==0||e.metaKey||e.ctrlKey||e.altKey||e.shiftKey||a.target==='_blank'||a.href===location.href||complete.current||leaving.current)return;if(busy||uncertain){e.preventDefault();e.stopPropagation();}else if(dirty){if(confirm('Tinggalkan isian yang belum disimpan?'))leaving.current=true;else{e.preventDefault();e.stopPropagation();}}};
  window.addEventListener('beforeunload',unload);document.addEventListener('click',click,true);return()=>{window.removeEventListener('beforeunload',unload);document.removeEventListener('click',click,true);};
 },[dirty,busy,uncertain]);
 const cancel=()=>{if(busy||uncertain)return;if(!dirty||confirm('Batalkan isian yang belum disimpan?')){leaving.current=true;onCancel();}};
 const submit=form.handleSubmit(async()=>{
  if(lock.current||uncertain||!command||!preview||preview.key!==key||checking)return;
  lock.current=true;setBusy(true);setSaveError('');let sent=false;
  try{
   remember(session,{...ids,kind});sent=true;
   const result=await call<Schema['PurchaseApplied']>('/commands',session,undefined,{...command,fingerprint:preview.data.fingerprint},true);
   if(result.document_id!==ids.document_id||result.event_id!==ids.event_id||result.revision!==(stored?.revision??0)+1)throw new ApiError({code:'write_unknown',message:'Respons Simpan tidak cocok; periksa status permintaan.',fields:[],request_id:ids.request_id},503);
   complete.current=true;forget(session);form.reset(values);onApplied(result);
  }catch(error){
   if(sent&&(!(error instanceof ApiError)||error.detail.code==='write_unknown')){setUncertain(true);onUncertain();}
   else{forget(session);setPreview(null);setSaveError(sent?errorText(error):'Status permintaan tidak dapat disimpan di browser. Simpan belum dikirim.');if(accessChanged(error))onAccessLost();}
  }finally{if(!complete.current){lock.current=false;setBusy(false);}}
 });
 if(!sourceMatches)return <div role="alert" className="receiving-error">Jenis sumber tidak sesuai. Buka kembali dari detail transaksi yang benar; tidak ada perubahan disimpan.</div>;
 const accountLabel=kind==='invoice'?'Akun utang pemasok':kind==='return'?'Akun kredit pemasok':'Diterima ke rekening';
 const showGain=assetReturn&&!!loadGainAccounts&&(gainNeeded||!!gainAccount);
 return <form className={'receiving-form'+(assetReturn?' asset-return':'')} onSubmit={submit}>
  <section className="receiving-section"><div className="receiving-heading"><div><span className="eyebrow">{source.supplier.label} · {assetReturn&&'Tagihan '}{source.number}{assetReturn&&' · '+date(source.source_on)}</span><h2>{deleting?'Hapus ':editing?'Ubah ':'Buat '}{names[kind]}</h2></div></div>
   {(!assetReturn||deleting)&&<p>{kind==='invoice'?'Tagihan memakai barang yang sudah diterima dan diakui. Stok tidak ditambah lagi.':kind==='return'?(assetReturn?'Pilih unit aset yang benar-benar dikembalikan. Kredit mengikuti nilai unit asal yang disetujui pemasok; dampak nilai buku dan penyusutan ditampilkan sebelum Simpan.':'Catat barang yang benar-benar dikembalikan. Nilainya menjadi kredit pemasok; kas belum bertambah.'):'Catat uang yang benar-benar diterima dari pemasok. Retur saja tidak membuat kas bertambah.'}</p>}
   {!assetReturn&&<dl className="receiving-facts">{source.warehouse&&<div><dt>Gudang</dt><dd>{source.warehouse.label}</dd></div>}{source.received_on&&<div><dt>Barang tiba</dt><dd>{date(source.received_on)}</dd></div>}{source.recognized_on!==source.received_on&&<div><dt>Tanggal pengakuan</dt><dd>{date(source.recognized_on)}</dd></div>}{kind!=='invoice'&&<div><dt>Tanggal {source.kind==='return'?'retur':'tagihan'}</dt><dd>{date(source.source_on)}</dd></div>}</dl>}
   {deleting&&<p>Hapus membalik pencatatan yang salah pada tanggal asal bila status dan periode mengizinkan. Ini tidak menyatakan barang diretur atau uang diterima.</p>}
  </section>
  {!deleting&&<fieldset className="receiving-section" disabled={busy||uncertain}>
   {assetReturn&&<><h3>Unit aset yang dikembalikan</h3><div className="return-units">{source.items.map((item,i)=><label className="check" key={item.order_item_id}><input type="checkbox" aria-label={'Kembalikan unit '+(item.asset?.ordinal??i+1)+' '+item.label} checked={values.items[i]?.quantity==='1'} disabled={micros(item.remaining)<1000000n} onChange={e=>form.setValue(('items.'+i+'.quantity')as`items.${number}.quantity`,e.target.checked?'1':'',{shouldDirty:true})}/><span><strong>{item.label}</strong><small>Unit {item.asset?.ordinal??i+1}{item.asset?.serial?' · Seri '+item.asset.serial:''}{item.asset?.location?' · '+item.asset.location:''}</small><small>Nilai tagihan {rupiah(item.value_minor)}{item.tax?' · PPN '+rupiah(item.tax.vat_minor):''}{micros(item.remaining)<1000000n?' · Tidak bisa diretur lagi':''}</small></span></label>)}</div></>}
   {accountNote&&!account&&<p role="status" className="receiving-hold">{accountNote}</p>}
   <div className="field-grid"><DateField label={kind==='invoice'?'Tanggal faktur pemasok':kind==='return'?'Tanggal barang dikembalikan':'Tanggal uang diterima'} value={values.day} max={session.today} readOnly={editing} onChange={value=>form.setValue('day',value,{shouldDirty:true})}/>
    {kind==='invoice'&&<><label>Nomor faktur pemasok<input required maxLength={120} {...form.register('vendor_number')}/></label><DateField optional label="Jatuh tempo (opsional)" value={values.due} min={values.day||undefined} onChange={value=>form.setValue('due',value,{shouldDirty:true})}/></>}
    <SearchSelect label={accountLabel} value={account} required load={loadAccounts} scope={scope(session).join('|')+'|purchasing|'+kind} onChange={choice=>{setAccount(choice);form.setValue('account',choice?.value??'',{shouldDirty:true});}} onAccessChanged={onAccessLost}/>
    <label>{assetReturn?'Nomor/referensi bukti retur atau kredit pemasok (wajib)':'Referensi'}<input required={assetReturn} maxLength={240} {...form.register('reference')}/></label></div>{assetReturn&&<><label className="check"><input type="checkbox" {...form.register('credit_confirmed')}/><span>Unit dan kredit penuh sesuai dokumen pemasok</span></label>{showGain&&<SearchSelect label="Akun laba pelepasan" required={gainNeeded} hint="Kredit pemasok melebihi nilai buku unit. Pilih akun pendapatan untuk selisihnya." value={gainAccount} load={loadGainAccounts!} scope={scope(session).join('|')+'|asset-return-gain'} onChange={choice=>{setGainAccount(choice);form.setValue('gain_account',choice?.value??'',{shouldDirty:true});}} onAccessChanged={onAccessLost}/>}<details className="form-extra"><summary>Ketentuan nilai dan pajak</summary><p>Aset diakui {date(source.recognized_on)}. Kredit mengikuti nilai unit asal; jika dokumen pemasok berbeda, retur ini belum dapat disimpan.</p>{source.items.map(item=>item.tax&&<p key={item.order_item_id}>PPN faktur asal {item.label}: {item.tax.label} ({item.tax.rate}%) · Neto {rupiah(item.tax.net_minor)} · PPN {rupiah(item.tax.vat_minor)} · Bruto {rupiah(item.tax.gross_minor)}. {item.tax.treatment==='aset'?'PPN dikapitalisasi dalam biaya aset.':'PPN Masukan terpisah dari nilai sumber.'}</p>)}<p>Pencatatan buku tidak menyatakan dokumen fiskal sudah diverifikasi oleh Lajur.</p></details></>}
   {kind==='refund'?<><p>Kredit pemasok tersedia {rupiah(source.available_minor)}. Tagihan asal tidak dilunasi otomatis.</p><label>Jumlah diterima (Rp)<input required inputMode="decimal" {...form.register('amount',{validate:v=>!!priceMinor(v)||'Isi jumlah positif, maksimal dua desimal.'})}/><span role={form.formState.errors.amount?'alert':undefined}>{form.formState.errors.amount?.message}</span></label></>:!assetReturn&&<><h3>{kind==='invoice'?'Barang yang ditagih':'Barang yang dikembalikan'}</h3><div className="receiving-items">{source.items.map((item,i)=><div className="receiving-item" key={item.order_item_id}><div><strong>{item.label}</strong><small>{kind==='invoice'?'Diterima':'Ditagih'} {amount(item.quantity)} {item.unit} · {kind==='invoice'?'Belum ditagih':'Bisa diretur'} {amount(item.remaining)} {item.unit}</small><small>{kind==='invoice'?'Nilai penerimaan':'Nilai tagihan'} {rupiah(item.value_minor)}</small>{item.tax&&<small>Snapshot PPN faktur asal: {item.tax.label} ({item.tax.rate}%) · Neto {rupiah(item.tax.net_minor)} · PPN {rupiah(item.tax.vat_minor)} · Bruto {rupiah(item.tax.gross_minor)}. {item.tax.treatment==='persediaan'?'PPN dikapitalisasi dalam biaya persediaan.':item.tax.treatment==='aset'?'PPN dikapitalisasi dalam biaya aset.':'PPN Masukan terpisah dari nilai sumber.'}</small>}</div><label>Jumlah ({item.unit})<input inputMode="decimal" aria-label={'Jumlah '+item.label} aria-invalid={!!form.formState.errors.items?.[i]?.quantity} aria-describedby={'purchase-item-'+item.order_item_id} {...form.register(('items.'+i+'.quantity')as`items.${number}.quantity`,{validate:v=>!v||isZero(v)||!!quantity(v)&&micros(quantity(v)!)<=micros(item.remaining)||'Isi jumlah sah yang tidak melampaui sisa sumber.'})}/><span id={'purchase-item-'+item.order_item_id} className="field-error">{form.formState.errors.items?.[i]?.quantity?.message}</span></label></div>)}</div><p className="muted">Kosongkan atau isi 0 untuk barang yang tidak {kind==='invoice'?'ditagih':'diretur'}. Harga dan PPN mengikuti {kind==='invoice'?'penerimaan':'tagihan'}.</p></>}
  </fieldset>}
  {editing&&<section className="receiving-section"><label>Alasan {deleting?'hapus':'perubahan'}<input required maxLength={240} disabled={busy||uncertain} {...form.register('reason')}/></label></section>}
  <section className="receiving-section receiving-impact" aria-labelledby="purchase-impact" aria-busy={checking}><h3 id="purchase-impact">Dampak sebelum Simpan</h3>
   {checking?<p role="status">Menghitung dampak…</p>:preview?.key===key?<><p>{preview.data.message}</p><div className="receiving-items">{preview.data.items.map(item=><div key={item.order_item_id}><strong>{item.label}</strong><span>{amount(item.quantity)} {item.unit} · Nilai {rupiah(item.value_minor)}</span><small>Sisa setelah ini {amount(item.remaining_after)} {item.unit}</small></div>)}</div>{preview.data.effect_kind==='asset'&&<p>Biaya perolehan dilepas {rupiah(preview.data.asset_cost_minor??'0')} · Akumulasi dilepas {rupiah(preview.data.accumulated_minor??'0')} · Nilai buku dilepas {rupiah(preview.data.carrying_minor??'0')} · Laba pelepasan {rupiah(preview.data.gain_minor??'0')}</p>}{preview.data.inventory_minor!=null&&<p>Persediaan keluar {rupiah(preview.data.inventory_minor)}{preview.data.input_vat_minor!=null&&<> · PPN Masukan berkurang {rupiah(preview.data.input_vat_minor)}</>}</p>}<strong>{kind==='return'?'Kredit pemasok':'Total'} {rupiah(preview.data.total_minor)}</strong>{preview.data.journal.length>0&&<div className="table-wrap" role="region" tabIndex={0} aria-label="Dampak jurnal"><table><caption>Termasuk pembalik bila ada</caption><thead><tr><th>Akun</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>{preview.data.journal.map((line,i)=><tr key={i}><td>{line.account} · {line.label}</td><td>{rupiah(line.debit_minor)}</td><td>{rupiah(line.credit_minor)}</td></tr>)}</tbody></table></div>}</>:<p role={previewError?'alert':'status'}>{previewError||(deleting?'Isi alasan Hapus untuk melihat pembalik.':assetReturn?'Pilih unit, isi tanggal, akun kredit dan nomor bukti, lalu konfirmasi kreditnya. Dampak resmi tampil otomatis.':'Lengkapi tanggal, akun dan rincian transaksi. Dampak resmi tampil otomatis.')}</p>}
   {previewError&&<button type="button" className="btn btn-outline-secondary" onClick={()=>setAttempt(n=>n+1)}>Hitung ulang dampak</button>}
  </section>
  {saveError&&<div role="alert" className="receiving-error">{saveError} Isian tetap ada.</div>}
  {uncertain&&<div role="alert" className="receiving-error">Hasil Simpan belum pasti. Isian dikunci; periksa status permintaan yang sama sebelum melakukan transaksi lain.</div>}
  <div className="receiving-actions"><button type="button" className="btn btn-outline-secondary" disabled={busy||uncertain} onClick={cancel}>Batal</button><button type="submit" className={'btn '+(deleting?'btn-danger':'btn-primary')} disabled={busy||uncertain||checking||!preview||preview.key!==key||!session.capabilities.write}>{busy?'Menyimpan…':deleting?'Hapus '+names[kind]:'Simpan '+names[kind]}</button></div>
 </form>;
}
