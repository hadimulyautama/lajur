import type {components} from '../api/purchasing.generated';
import {request, type Session} from '../receiving/api';
export {ApiError, accessChanged, date, isZero, priceMinor, priceInput, quantity, rupiah, scope} from '../receiving/api';
export type {Session};
export type Schema = components['schemas'];
export const PREFIX='/api/v1/purchasing/settlements';
export const call=<T>(path:string,session:Session|null,signal?:AbortSignal,body?:unknown,writing=false)=>request<T>(path,session,signal,body,writing,PREFIX);
export type Kind='invoice'|'return'|'refund';
export type Source=Schema['PurchaseSource'];
export type Stored=Schema['PurchaseStored'];
export type Pending={request_id:string;event_id:string;document_id:string;kind:Kind};
const pendingKey=(s:Session)=>'lajur-purchasing-pending:'+s.actor_id+':'+s.company_id;
export function remember(s:Session,p:Pending){sessionStorage.setItem(pendingKey(s),JSON.stringify(p));}
// Failure to clear browser bookkeeping must not turn a verified server ACK
// into an unknown write or make the pre-POST storage-error path throw again.
export function forget(s:Session){try{sessionStorage.removeItem(pendingKey(s));return true;}catch{return false;}}
export function pending(s:Session):Pending|null{
 try{
  const p=JSON.parse(sessionStorage.getItem(pendingKey(s))??'null');
  return p&&['invoice','return','refund'].includes(p.kind)&&[p.request_id,p.event_id,p.document_id].every(v=>typeof v==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(v))?p:null;
 }catch{return null;}
}
