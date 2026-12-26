import {request,ApiError,type Session} from '../receiving/api';
import {recoveryStore,uuid,type InvalidPending} from '../components/exactRecovery';
import type {components} from '../api/asset-adjustment.generated';
export type Schema=components['schemas'];export type Command=Schema['Command'];export type Input=Schema['Input'];export type {Session,InvalidPending};
export const PREFIX='/api/v1/assets/adjustments';
export const call=<T>(path:string,s:Session|null,signal?:AbortSignal,body?:unknown,writing=false)=>request<T>(path,s,signal,body,writing,PREFIX);
export const fields:Record<string,string[]>={renovasi:['komponen','sumber','jumlah','umur','residu','mulai'],ganti_komponen:['komponen','sumber','akun_rugi','baru_id','nama','hasil_pelepasan','jumlah','umur','residu','mulai'],mulai_komponen:['komponen','mulai'],hentikan_permanen:['komponen'],pisah_komponen:['jumlah_komponen']};
export function validInput(p:unknown):p is Input{
 if(!p||typeof p!=='object'||Array.isArray(p))return false;const v=p as Input;
 if(!fields[v.jenis]||!/^([0-9]|[1-9][0-9]{1,2})$/.test(v.versi??''))return false;
 const keys=['versi','jenis','efektif','alasan','referensi',...fields[v.jenis]];
 if(v.jenis==='pisah_komponen'){const n=Number(v.jumlah_komponen);if(!Number.isInteger(n)||n<2||n>50)return false;for(let i=0;i<n;i++)for(const k of['id','nama','biaya','akumulasi','residu','umur','mulai'])keys.push(`c${i}_${k}`);}
 return Object.keys(v).length===keys.length&&keys.every(k=>typeof v[k]==='string'&&v[k].length<=2000&&!/[\u0000-\u001f\u007f-\u009f]/.test(v[k]))&&['alasan','referensi'].every(k=>v[k].trim()===v[k]&&v[k].length>0&&v[k].length<=240)&&/^\d{4}-\d{2}-\d{2}$/.test(v.efektif);
}
const store=recoveryStore<Command>('lajur-asset-adjustment-pending',(v,s):v is Command=>{
 if(!v||typeof v!=='object')return false;const c=v as Command;
 return Object.keys(c).sort().join(',')==='asset_id,company_id,fingerprint,input,request_id'&&c.company_id===s.company_id&&uuid(c.asset_id)&&uuid(c.request_id)&&c.asset_id!==c.request_id&&/^[a-f0-9]{64}$/.test(c.fingerprint)&&validInput(c.input);
});
export const remember=store.remember,pending=store.pending,forget=store.forget;
export function verifiedAck(a:Schema['Applied'],c:Command,s:Session,assetId?:string){return !!a&&a.company_id===s.company_id&&a.asset_id===c.asset_id&&a.request_id===c.request_id&&uuid(a.asset_id)&&uuid(a.receipt_id)&&(!assetId||a.asset_id===assetId);}
export function knownRollback(e:unknown,c:Command){return e instanceof ApiError&&[409,422].includes(e.status)&&['validation','conflict','period_closed','insufficient_source'].includes(e.detail.code)&&e.detail.request_id===c.request_id;}
