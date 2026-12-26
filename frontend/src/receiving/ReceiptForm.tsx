import {useCallback,useEffect,useMemo,useRef,useState} from 'react';
import {useForm} from 'react-hook-form';
import {useQueryClient} from '@tanstack/react-query';
import {useBlocker,useNavigate} from 'react-router-dom';
import {DateField} from '../components/DateField';
import {SearchSelect,ChoiceAccessChanged,type Choice} from '../components/SearchSelect';
import {ApiError,amount,COMMANDS,request,scope,quantity,isZero,priceMinor,priceInput,rupiah,remember,forget,type Schema,type Session} from './api';
type Values={warehouse_id:string;received_on:string;delivery_number:string;reference:string;verified:boolean;control_on:string;grni_account:string;evidence:string;reason:string;items:{order_item_id:string;quantity:string;price:string}[]};
type Props={session:Session;order:Schema['Order'];receipt?:Schema['Receipt'];action?:'update'|'recognize'|'delete';returnTo?:string;onUncertain:()=>void;onAccessLost:()=>void};
const TAX:Record<string,string>={belum_ditetapkan:'PPN belum ditetapkan',tanpa_pajak:'tanpa PPN',belum_termasuk:'belum termasuk PPN',termasuk:'sudah termasuk PPN'};
/** The order price is the cost only where no tax has to be judged. */
const agreedPrice=(item:Schema['OrderItem'])=>item.order_price_minor&&item.order_price_minor!=='0'&&item.tax_mode==='tanpa_pajak'?priceInput(item.order_price_minor):'';
const status=(error:unknown)=>error instanceof Error?error.message:'Periksa isian dan coba lagi.';
export function ReceiptForm({session,order,receipt,action,returnTo='/',onUncertain,onAccessLost}:Props){
 const navigate=useNavigate(),cache=useQueryClient();const original=receipt?.input;
 const [warehouse,setWarehouse]=useState<Choice|null>(receipt?.summary.warehouse??null);
 const [grni,setGrni]=useState<Choice|null>(original?.recognition?{value:original.recognition.grni_account,label:original.recognition.grni_account}:null);
 const [ids]=useState(()=>({request_id:crypto.randomUUID(),event_id:crypto.randomUUID(),receipt_id:receipt?.summary.id??crypto.randomUUID()}));
 const defaults:Values={warehouse_id:original?.warehouse_id??'',received_on:original?.received_on??session.today,delivery_number:original?.delivery_number??'',reference:original?.reference??'',verified:!!original?.recognition||action==='recognize',control_on:original?.recognition?.control_on??session.today,grni_account:original?.recognition?.grni_account??'',evidence:original?.recognition?.evidence??'',reason:'',items:order.items.map(item=>({order_item_id:item.id,quantity:original?.items.find(x=>x.order_item_id===item.id)?.quantity??'',price:original?.recognition?.costs.find(x=>x.order_item_id===item.id)?priceInput(original.recognition.costs.find(x=>x.order_item_id===item.id)!.unit_cost_minor):agreedPrice(item)}))};
 const form=useForm<Values>({defaultValues:defaults,mode:'onChange',reValidateMode:'onChange'});const values=form.watch();const [preview,setPreview]=useState<{key:string;data:Schema['Preview']}|null>(null);
 const [previewError,setPreviewError]=useState('');const[previewAttempt,setPreviewAttempt]=useState(0);const [saveError,setSaveError]=useState('');const [busy,setBusy]=useState(false);const [checking,setChecking]=useState(false);const [uncertain,setUncertain]=useState(false);
 const lock=useRef(false);const completed=useRef(false);const dirty=form.formState.isDirty;
 const leaving=useRef(false);
 const blocker=useBlocker(({currentLocation,nextLocation})=>!leaving.current&&!completed.current&&(dirty||busy||uncertain)&&currentLocation.key!==nextLocation.key);
 useEffect(()=>{
  if(blocker.state!=='blocked')return;
  if(busy||uncertain){blocker.reset();return;}
  if(confirm('Tinggalkan isian yang belum disimpan?')){leaving.current=true;blocker.proceed();}else blocker.reset();
 },[blocker,busy,uncertain]);
 const deleting=action==='delete';const physicalLocked=action==='recognize';
 const command=useMemo<Schema['Command']|null>(()=>{
  if(deleting)return {...ids,company_id:session.company_id,order_id:order.summary.id,order_revision:order.summary.revision,revision:receipt!.summary.revision,action:'delete',reason:values.reason.trim(),input:null,fingerprint:null};
  const selected=values.items.filter(x=>x.quantity.trim()!==''&&!isZero(x.quantity));
  if(!values.warehouse_id||!values.received_on||!selected.length||selected.some(x=>!quantity(x.quantity)))return null;
  let recognition:Schema['Recognition']|null=null;
  if(values.verified){
   if(!values.control_on||!values.grni_account||!values.evidence.trim()||selected.some(x=>!priceMinor(x.price)))return null;
   recognition={control_on:values.control_on,grni_account:values.grni_account,evidence:values.evidence.trim(),costs:selected.map(x=>({order_item_id:x.order_item_id,unit_cost_minor:priceMinor(x.price)!}))};
  }
  return {...ids,company_id:session.company_id,order_id:order.summary.id,order_revision:order.summary.revision,revision:receipt?.summary.revision??0,action:action??'receive',reason:values.reason.trim(),fingerprint:null,input:{warehouse_id:values.warehouse_id,received_on:values.received_on,delivery_number:values.delivery_number,reference:values.reference,items:selected.map(x=>({order_item_id:x.order_item_id,quantity:quantity(x.quantity)!})),recognition}};
 },[JSON.stringify(values),ids,session.company_id,order.summary.id,order.summary.revision,receipt?.summary.revision,action,deleting]);
 const key=JSON.stringify(command);
 useEffect(()=>{
  setPreview(null);setPreviewError('');
  if(!command||action&&!command.reason||uncertain)return;
  const controller=new AbortController();
  const timer=setTimeout(()=>{setChecking(true);void request<Schema['Preview']>('/preview',session,controller.signal,command).then(data=>{if(!controller.signal.aborted)setPreview({key,data});}).catch(error=>{if(controller.signal.aborted)return;setPreviewError(status(error));if(error instanceof ApiError&&[401,403].includes(error.status))onAccessLost();}).finally(()=>{if(!controller.signal.aborted)setChecking(false);});},250);
  return()=>{clearTimeout(timer);controller.abort();setChecking(false);};
 },[key,uncertain,previewAttempt]);
 useEffect(()=>{
  const leave=(e:BeforeUnloadEvent)=>{if(!completed.current&&!leaving.current&&(dirty||busy||uncertain)){e.preventDefault();e.returnValue='';}};
  const click=(e:MouseEvent)=>{const anchor=(e.target as Element)?.closest('a');if(!anchor||e.defaultPrevented||e.button!==0||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||!anchor.href||anchor.target==='_blank')return;const u=new URL(anchor.href,location.href);if(u.href===location.href||completed.current||leaving.current)return;if(u.origin===location.origin&&(u.pathname==='/pembelian/penerimaan'||u.pathname.startsWith('/pembelian/penerimaan/')))return;if(busy||uncertain){e.preventDefault();e.stopPropagation();return;}if(dirty){if(!confirm('Tinggalkan isian yang belum disimpan?')){e.preventDefault();e.stopPropagation();}else leaving.current=true;}};
  window.addEventListener('beforeunload',leave);document.addEventListener('click',click,true);return()=>{window.removeEventListener('beforeunload',leave);document.removeEventListener('click',click,true);};
 },[dirty,busy,uncertain]);
 const loadChoice=useCallback((kind:'warehouse'|'grni_account')=>async(q:string,page:number,signal:AbortSignal)=>{try{return await request<Schema['ChoicePage']>('/choices?'+new URLSearchParams({kind,q,page:String(page)}),session,signal);}catch(e){if(e instanceof ApiError&&[401,403].includes(e.status))throw new ChoiceAccessChanged();throw e;}},[session]);
 const cancel=()=>{if(busy||uncertain)return;if(!dirty||confirm('Batalkan isian yang belum disimpan?')){leaving.current=true;navigate(receipt?'/'+receipt.summary.id:returnTo,{state:{returnTo}});}};
 const submit=form.handleSubmit(async()=>{
  if(lock.current||!command||!preview||preview.key!==key||uncertain)return;lock.current=true;setBusy(true);setSaveError('');
  let sent=false;try{
   remember(session,ids);sent=true;
   const applied=await request<Schema['Applied']>(COMMANDS,session,undefined,{...command,fingerprint:preview.data.fingerprint},true);
   if(applied.receipt_id!==ids.receipt_id||applied.event_id!==ids.event_id||applied.revision!==(receipt?.summary.revision??0)+1)throw new ApiError({code:'write_unknown',message:'Respons Simpan tidak cocok. Periksa status permintaan sebelum melanjutkan.',fields:[],request_id:ids.request_id},503);
   completed.current=true;forget(session);form.reset(values);await cache.invalidateQueries({queryKey:['receiving',...scope(session)]});navigate('/'+applied.receipt_id,{replace:true,state:{returnTo}});
  }catch(error){
   if(sent&&(!(error instanceof ApiError)||error.detail.code==='write_unknown')){setUncertain(true);onUncertain();}
   else{forget(session);setSaveError(sent?status(error):'Penyimpanan status pada browser tidak tersedia. Simpan belum dikirim.');setPreview(null);if(error instanceof ApiError&&[401,403].includes(error.status))onAccessLost();}
  }finally{if(!completed.current){setBusy(false);lock.current=false;}}
 });
 return <form onSubmit={submit} className="receiving-form" noValidate={false}>
  <div className="receiving-section"><div className="receiving-heading"><div><span className="eyebrow">{order.summary.number} · {order.summary.supplier.label}</span><h2>{deleting?'Hapus penerimaan':physicalLocked?'Akui stok penerimaan':receipt?'Ubah penerimaan':'Terima barang'}</h2></div></div>
   <p>{deleting?'Penerimaan dihapus dari saldo aktif. Jurnal asal dan riwayat tetap ada; pembalik dibuat bila diperlukan.':physicalLocked?'Barang fisik yang sama akan diakui sebagai persediaan. Tidak menerima barang lagi.':'Isi jumlah yang benar-benar tiba. Sisa pesanan tetap terbuka.'}</p>
  </div>
  <fieldset disabled={busy||uncertain||deleting||physicalLocked} className="receiving-section">
   <div className="field-grid"><SearchSelect label="Gudang penerima" value={warehouse} required load={loadChoice('warehouse')} scope={scope(session).join('|')+'|warehouse'} onChange={choice=>{setWarehouse(choice);form.setValue('warehouse_id',choice?.value??'',{shouldDirty:true});}} onAccessChanged={onAccessLost}/>
    <DateField label="Tanggal barang tiba" value={values.received_on} max={session.today} readOnly={deleting||physicalLocked} onChange={value=>form.setValue('received_on',value,{shouldDirty:true})}/>
    <label>Nomor surat jalan pemasok<input maxLength={120} {...form.register('delivery_number')}/></label>
    <label>Referensi<input maxLength={240} {...form.register('reference')}/></label></div>
   <h3>Barang diterima</h3><div className="receiving-items">{order.items.map((item,index)=><div className="receiving-item" key={item.id}>
    <div><strong>{item.label}</strong><small>Dipesan {amount(item.ordered)} {item.source_unit} · Sudah tiba {amount(item.received)} · Sisa {amount(item.remaining)}</small><small>Masuk stok buku {amount(item.recognized)} {item.source_unit}</small><small>1 {item.source_unit} memakai rasio {item.ratio_base}/{item.ratio_source} {item.base_unit} dari pesanan.</small></div>
    <label>Jumlah tiba ({item.source_unit})<input inputMode="decimal" aria-invalid={!!form.formState.errors.items?.[index]?.quantity} aria-describedby={'receiving-quantity-error-'+item.id} aria-label={'Jumlah tiba '+item.label} {...form.register(('items.'+index+'.quantity') as `items.${number}.quantity`,{validate:v=>!v||isZero(v)||!!quantity(v)||'Maksimal enam angka desimal.'})}/><span id={'receiving-quantity-error-'+item.id} className="field-error">{form.formState.errors.items?.[index]?.quantity?.message}</span></label>
   </div>)}</div><p className="muted">Kosongkan atau isi 0 untuk barang yang belum tiba. Harga dan jumlah resmi diperiksa ulang saat Simpan.</p>
  </fieldset>
  {!deleting&&<fieldset className="receiving-section" disabled={busy||uncertain}>
   <label className="check"><input type="checkbox" disabled={physicalLocked||!!original?.recognition} {...form.register('verified')}/> Sekaligus catat ke persediaan perusahaan</label>
   <p className="muted">{values.verified?'Pilih setelah kendali dan biaya seluruh item terverifikasi. Stok buku dan nilai persediaan akan bertambah. Kewajiban dicatat sebagai barang diterima belum ditagih; ini bukan tagihan atau PPN.':'Saat ini hanya mencatat barang tiba. Belum menambah stok buku, utang, atau jurnal sampai kendali dan biaya terverifikasi.'}</p>
   {values.verified&&<><div className="field-grid"><DateField label="Tanggal pengakuan persediaan" value={values.control_on} min={values.received_on||undefined} max={session.today} onChange={value=>form.setValue('control_on',value,{shouldDirty:true})}/>
    <SearchSelect label="Akun barang diterima belum ditagih" required value={grni} load={loadChoice('grni_account')} scope={scope(session).join('|')+'|grni'} onChange={choice=>{setGrni(choice);form.setValue('grni_account',choice?.value??'',{shouldDirty:true});}} onAccessChanged={onAccessLost}/></div>
    <label>Dasar verifikasi<input required maxLength={240} placeholder="Dokumen atau bukti kendali dan biaya" {...form.register('evidence')}/></label>
    <p className="muted">Harga per satuan pesanan, tanpa pemisah ribuan. Contoh: 250000 atau 250000,50. Dasar harga baris yang sudah diakui tetap mengikuti histori.</p>
    {order.items.map((item,index)=>values.items[index]?.quantity&&!isZero(values.items[index]?.quantity??'')&&<label key={item.id}>Biaya persediaan / {item.source_unit} ({item.ratio_base}/{item.ratio_source} {item.base_unit}) · {item.label}<input required inputMode="decimal" aria-invalid={!!form.formState.errors.items?.[index]?.price} aria-describedby={'receiving-price-error-'+item.id} {...form.register(('items.'+index+'.price') as `items.${number}.price`,{validate:v=>!!priceMinor(v)||'Isi harga positif, maksimal dua angka desimal.'})}/><span id={'receiving-price-error-'+item.id} className="field-error">{form.formState.errors.items?.[index]?.price?.message}</span>{item.order_price_minor&&<small className="muted">Harga Pemesanan {rupiah(item.order_price_minor)} / {item.source_unit}{item.tax_mode?', '+TAX[item.tax_mode]:''}.{item.tax_mode==='tanpa_pajak'?' Bisa diubah.':' Isi biaya yang sudah diverifikasi.'}</small>}</label>)}
   </>}
  </fieldset>}
  {action&&<div className="receiving-section"><label>Alasan {deleting?'hapus':'perubahan'}<input required maxLength={240} disabled={busy||uncertain} {...form.register('reason')}/></label></div>}
  <section className="receiving-section receiving-impact" aria-labelledby="impact-title" aria-busy={checking}>
   <h3 id="impact-title">Dampak sebelum Simpan</h3>
   {checking?<p role="status">Menghitung dampak…</p>:preview?.key===key?<><p>{preview.data.message}</p><div className="receiving-items">{preview.data.items.map(item=><div key={item.order_item_id}><strong>{item.label}</strong><span>{amount(item.quantity)} {item.source_unit} → {amount(item.base_quantity)} {item.base_unit}</span><small>Sisa sesudah ini {amount(item.remaining_after)} {item.source_unit} · Nilai {rupiah(item.value_minor)}</small></div>)}</div><strong>Total nilai {rupiah(preview.data.total_minor)}</strong>
    {preview.data.journal.length>0&&<div className="table-wrap" role="region" tabIndex={0} aria-label="Rincian dampak jurnal"><table><caption>Jurnal termasuk pembalik bila ada</caption><thead><tr><th>Akun</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>{preview.data.journal.map((line,i)=><tr key={i}><td>{line.account} · {line.label}</td><td>{rupiah(line.debit_minor)}</td><td>{rupiah(line.credit_minor)}</td></tr>)}</tbody></table></div>}
   </>:<p role={previewError?'alert':'status'}>{previewError||(deleting?'Isi alasan Hapus untuk melihat pembalik dan dampaknya.':'Pilih gudang dan isi sedikitnya satu jumlah tiba lebih dari 0. Lengkapi data biaya jika sekaligus mencatat persediaan. Dampak tampil otomatis.')}</p>}
   {previewError&&<button type="button" className="btn btn-outline-secondary" onClick={()=>setPreviewAttempt(n=>n+1)}>Hitung ulang dampak</button>}
  </section>
  {saveError&&<div role="alert" className="receiving-error">{saveError} Isian tetap ada. Periksa dan ubah isian sebelum menghitung ulang.</div>}
  {uncertain&&<div role="alert" className="receiving-error">Hasil Simpan belum pasti. Isian dikunci untuk mencegah transaksi ganda. Gunakan Periksa status di atas.</div>}
  <div className="receiving-actions"><button type="button" className="btn btn-outline-secondary" onClick={cancel} disabled={busy||uncertain}>Batal</button><button type="submit" className={'btn '+(deleting?'btn-danger':'btn-primary')} disabled={busy||uncertain||!session.capabilities.write||!preview||preview.key!==key||checking}>{busy?'Menyimpan…':deleting?'Hapus penerimaan':physicalLocked?'Akui stok':'Simpan Penerimaan'}</button></div>
 </form>;
}
