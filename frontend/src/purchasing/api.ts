import type {components} from '../api/purchasing.generated';
import {request, type Session} from '../receiving/api';
export {ApiError, date, isZero, priceMinor, priceInput, quantity, rupiah, scope} from '../receiving/api';
export type {Session};
export type Schema = components['schemas'];
export const PREFIX='/api/v1/purchasing/settlements';
export const call=<T>(path:string,session:Session,signal?:AbortSignal,body?:unknown,writing=false)=>request<T>(path,session,signal,body,writing,PREFIX);
export type Kind='invoice'|'return'|'refund';
export type Source={kind:'receipt'|'invoice'|'return';document_id:string;version_id:string;revision:number;number:string;supplier:{value:string;label:string};warehouse:{value:string;label:string};received_on:string;recognized_on:string;source_on:string;available_minor:string;items:{order_item_id:string;label:string;unit:string;base_unit:string;quantity:string;remaining:string;value_minor:string}[]};
export type Stored={document_id:string;event_id:string;revision:number;number:string;kind:Kind;source:Source;input:Schema['InvoiceInput']|Schema['ReturnInput']|Schema['RefundInput']};
export type Pending={request_id:string;event_id:string;document_id:string;kind:Kind};
const pendingKey=(s:Session)=>'lajur-purchasing-pending:'+s.actor_id+':'+s.company_id;
export function remember(s:Session,p:Pending){sessionStorage.setItem(pendingKey(s),JSON.stringify(p));}
export function forget(s:Session){sessionStorage.removeItem(pendingKey(s));}
export function pending(s:Session):Pending|null{
 try{
  const p=JSON.parse(sessionStorage.getItem(pendingKey(s))??'null');
  return p&&['invoice','return','refund'].includes(p.kind)&&[p.request_id,p.event_id,p.document_id].every(v=>typeof v==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(v))?p:null;
 }catch{return null;}
}
