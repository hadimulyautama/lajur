import {recoveryStore,uuid,type InvalidPending} from '../components/exactRecovery';
import type {components,paths} from '../api/generated';
export type Schema = components['schemas'];
export type Session = Schema['Bootstrap'];
export class ApiError extends Error {
  constructor(public detail:Schema['Error'],public status:number){super(detail.message);}
}
export function accessChanged(error:unknown){return error instanceof ApiError&&([401,403].includes(error.status)||error.status===409&&error.detail.fields.some(f=>f&&['company_id','context'].includes(f.field)));}
export const PREFIX='/api/v1/purchasing/receiving';
const commandPath:keyof paths='/api/v1/purchasing/receiving/commands';
export const COMMANDS=commandPath.slice(PREFIX.length);
export async function request<T>(path:string,session:Session|null,signal?:AbortSignal,body?:unknown,writing=false,prefix=PREFIX):Promise<T>{
  const headers:Record<string,string>={'Accept':'application/json'};
  if(session)headers['X-Lajur-Company']=session.company_id;
  if(body!==undefined){headers['Content-Type']='application/json';if(session)headers['X-CSRF-Token']=session.csrf_token;}
  let response:Response;
  try{response=await fetch(prefix+path,{method:body===undefined?'GET':'POST',credentials:'same-origin',cache:'no-store',headers,signal,body:body===undefined?undefined:JSON.stringify(body)});}
  catch(error){if(signal?.aborted)throw error;throw new ApiError({code:writing?'write_unknown':'unavailable',message:writing?'Hasil Simpan belum pasti. Periksa status permintaan ini; jangan membuat transaksi baru.':'Data belum dapat dimuat. Isian tetap tersimpan di halaman.',fields:[],request_id:null},503);}
  let value:unknown;
  try{value=await response.json();}catch{throw new ApiError({code:writing?'write_unknown':'unavailable',message:'Respons belum dapat dipastikan. Periksa status sebelum mengulangi Simpan.',fields:[],request_id:null},503);}
  if(!response.ok){
    const v=value as Partial<Schema['Error']>;
    if(typeof v?.code==='string'&&typeof v.message==='string'&&Array.isArray(v.fields))throw new ApiError(v as Schema['Error'],response.status);
    throw new ApiError({code:writing?'write_unknown':'unavailable',message:'Layanan belum tersedia.',fields:[],request_id:null},response.status);
  }
  return value as T;
}
export function scope(s:Session){return [s.actor_id,s.company_id];}
export const pendingKey=(s:Session)=>'lajur-receiving-pending:'+s.actor_id+':'+s.company_id;
export type Pending=Pick<Schema['Command'],'request_id'|'receipt_id'|'event_id'>;
const store=recoveryStore<Pending>('lajur-receiving-pending',(value,_scope):value is Pending=>{
 if(!value||typeof value!=='object')return false;
 const p=value as Partial<Pending>;
 return [p.request_id,p.receipt_id,p.event_id].every(uuid)&&new Set([p.request_id,p.receipt_id,p.event_id]).size===3;
});
export const pending=store.pending;
export function remember(s:Session,c:Pending){return store.remember(s,{request_id:c.request_id,receipt_id:c.receipt_id,event_id:c.event_id});}
export const forget=store.forget;
export type {InvalidPending};
export function date(value:string){const [y,m,d]=value.split('-');return d&&m&&y?d+'-'+m+'-'+y:value;}
export {rupiah} from '../components/money';
export function quantity(raw:string):string|null{
 const value=raw.trim().replace(',','.');
 if(!/^(0|[1-9][0-9]{0,9})(\.[0-9]{1,6})?$/.test(value))return null;
 const parts=value.split('.');const units=BigInt(parts[0])*1000000n+BigInt((parts[1]??'').padEnd(6,'0'));
 return units>0n&&units<=1000000000000000n?value:null;
}
export function priceMinor(raw:string):string|null{
 const value=raw.trim().replace(',','.');
 if(!/^(0|[1-9][0-9]{0,12})(\.[0-9]{1,2})?$/.test(value))return null;
 const parts=value.split('.');const minor=BigInt(parts[0])*100n+BigInt((parts[1]??'').padEnd(2,'0'));
 return minor>0n&&minor<=999999999999999n?minor.toString():null;
}
export const priceInput=(minor:string)=>{const v=BigInt(minor);return (v/100n).toString()+','+(v%100n).toString().padStart(2,'0');};

export function isZero(raw:string){return /^0([.,]0{1,6})?$/.test(raw.trim());}
export function returnPath(value:unknown,fallback='/'){
 if(typeof value!=='string'||value.length>1400)return fallback;
 try{const u=new URL(value,'https://return.invalid');if(u.origin==='https://return.invalid'&&['/','/orders'].includes(u.pathname)&&[...u.searchParams.keys()].every(x=>['q','page','per_page'].includes(x)))return u.pathname+u.search;}catch{/* invalid state */}
 return fallback;
}
/** Quantities as people here write them; the API keeps a point. */
export const amount=(value:string)=>value.replace('.',',');
