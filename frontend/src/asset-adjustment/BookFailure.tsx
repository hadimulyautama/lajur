import {Alert,Button} from 'react-bootstrap';
import {ApiError} from '../receiving/api';
type Step={href:string;label:string};
/** Why the book could not be read. Only the API decides eligibility; this names it. */
export function explain(error:Error,assetId?:string,canEdit=false):{title:string;message:string;step?:Step;trace?:string}{
 const root=assetId?'/aset-tetap/'+assetId:null;
 if(!(error instanceof ApiError))return{title:'Aset belum dapat dibuka',message:error.message};
 const field=error.detail.fields.find(f=>f?.field?.startsWith('eligibility.'))?.field;
 if(error.status===409&&field){
  const steps:Record<string,Step|null>={
   'eligibility.depreciation_choice':canEdit?{href:root+'/form/ubah_info',label:'Ubah informasi'}:null,
   'eligibility.accounts':{href:root+'/akun',label:'Periksa akun aset'},
   'eligibility.depreciation_schedule':{href:root+'/posting-buku',label:'Riwayat pembukuan'},
   'eligibility.depreciation_reversal':{href:root+'/koreksi-buku',label:'Riwayat pembalik'}};
  return{title:'Penyesuaian belum tersedia',message:error.detail.message,step:root?steps[field]??undefined:undefined};
 }
 if(error.status===401||error.status===403)return{title:'Akses tidak tersedia',message:error.detail.message};
 if(error.status===404)return{title:'Aset tidak ditemukan',message:error.detail.message};
 if(error.status===409)return{title:'Data aset berubah saat dibaca',message:error.detail.message};
 const trace=error.detail.request_id??undefined;
 // The API could not name a cause, so neither does the page.
 if(error.detail.fields.some(f=>f?.field==='read.unverified'))return{title:'Pembacaan belum dapat diverifikasi',message:error.detail.message,trace};
 return{title:'Layanan belum dapat membaca aset',message:error.detail.message+' Syarat aset belum dapat diperiksa.',trace};
}
export function BookFailure({error,assetId,canEdit,busy,onReload}:{error:Error;assetId?:string;canEdit?:boolean;busy:boolean;onReload:()=>void}){
 const {title,message,step,trace}=explain(error,assetId,canEdit);
 return <Alert variant="warning" role="alert"><h2 className="asset-failure-title">{title}</h2><p>{message}</p>{trace&&<p className="asset-failure-trace">Kode penelusuran: {trace}</p>}
  <div className="asset-failure-actions">{step&&<a className="btn btn-primary" href={step.href}>{step.label}</a>}
  <Button variant={step?'outline-primary':'primary'} aria-disabled={busy} onClick={()=>{if(!busy)onReload();}}>{busy?'Memuat…':'Muat ulang aset'}</Button></div></Alert>;
}
