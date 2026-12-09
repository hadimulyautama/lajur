import type {components} from '../api/advances.generated';
import {request,type Session} from '../receiving/api';
export {ApiError,accessChanged,date,rupiah,scope,priceInput,priceMinor} from '../receiving/api';
export type {Session};
export type Schema=components['schemas'];
export type Kind='advance'|'allocation';
export const PREFIX='/api/v1/purchasing/advances';
export const call=<T>(path:string,session:Session|null,signal?:AbortSignal,body?:unknown,writing=false)=>request<T>(path,session,signal,body,writing,PREFIX);
export type Pending=Pick<Schema['MoneyCommand'],'request_id'|'document_id'|'event_id'>;
const key=(s:Session)=>'lajur-advance-pending:'+s.actor_id+':'+s.company_id;
export function remember(s:Session,value:Pending){sessionStorage.setItem(key(s),JSON.stringify(value));}
export function forget(s:Session){try{sessionStorage.removeItem(key(s));return true;}catch{return false;}}
export function pending(s:Session):Pending|null{try{const p=JSON.parse(sessionStorage.getItem(key(s))??'null');return p&&[p.request_id,p.event_id,p.document_id].every(v=>typeof v==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(v))?p:null;}catch{return null;}}
export function path(order:string){return '/dp/pesanan/'+order;}
