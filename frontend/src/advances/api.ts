import {recoveryStore,uuid,type RecoveryScope} from '../components/exactRecovery';
export type {InvalidPending} from '../components/exactRecovery';
import type {components} from '../api/advances.generated';
import {request,type Session} from '../receiving/api';
export {ApiError,accessChanged,date,scope,priceInput,priceMinor} from '../receiving/api';
export type {Session};
export {rupiah} from '../components/money';
export type Schema=components['schemas'];
export type Kind='advance'|'allocation';
export const PREFIX='/api/v1/purchasing/advances';
export const call=<T>(path:string,session:Session|null,signal?:AbortSignal,body?:unknown,writing=false)=>request<T>(path,session,signal,body,writing,PREFIX);
export type Display={order_number:string;date:string;amount_minor:string;reference:string;cash_label?:string;account_label?:string;dp_label?:string;invoice_label?:string};
export type Pending=Pick<Schema['MoneyCommand'],'request_id'|'document_id'|'event_id'>&{version:1;actor_id:string;company_id:string;command:Schema['MoneyCommand'];display:Display};
function valid(p:unknown,s:RecoveryScope):p is Pending{
 if(!p||typeof p!=='object')return false;const v=p as Pending,c=v.command;
 if(v.version!==1||v.actor_id!==s.actor_id||v.company_id!==s.company_id||![v.request_id,v.event_id,v.document_id].every(uuid)||!c||c.company_id!==s.company_id||c.request_id!==v.request_id||c.event_id!==v.event_id||c.document_id!==v.document_id)return false;
 if(!['advance','allocation'].includes(c.kind)||!['create','update','delete'].includes(c.action)||!Number.isInteger(c.revision)||c.revision<0||c.revision>1000000||typeof c.reason!=='string'||typeof c.fingerprint!=='string'||!/^[0-9a-f]{64}$/.test(c.fingerprint))return false;
 const source=(r:unknown)=>{if(!r||typeof r!=='object')return false;const a=r as Schema['MoneySourceRef'];return uuid(a.document_id)&&uuid(a.version_id)&&Number.isInteger(a.revision)&&a.revision>0&&a.revision<=1000000;};
 if(!c.source||!source(c.source.order)||c.kind==='allocation'&&(!source(c.source.advance)||!source(c.source.invoice))||c.kind==='advance'&&(c.source.advance!==null||c.source.invoice!==null))return false;
 if(c.action==='delete'){if(c.input!==null)return false;}else{const i=c.input;if(!i||typeof i.date!=='string'||typeof i.amount_minor!=='string'||typeof i.reference!=='string'||c.kind==='advance'&&(!('cash_account'in i)||typeof i.cash_account!=='string'||typeof i.advance_account!=='string'))return false;}
 if(!v.display||!['cash_label','account_label','dp_label','invoice_label'].every(k=>v.display[k as keyof Display]===undefined||typeof v.display[k as keyof Display]==='string'))return false;
 if(c.input&&(v.display.date!==c.input.date||v.display.amount_minor!==c.input.amount_minor||v.display.reference!==c.input.reference))return false;
 return !!v.display&&['order_number','date','amount_minor','reference'].every(k=>typeof v.display[k as keyof Display]==='string')&&/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(v.display.date)&&/^[1-9][0-9]{0,14}$/.test(v.display.amount_minor);
}
const store=recoveryStore<Pending>('lajur-advance-pending',valid);
/** Exact body is stored before dispatch. Recovery never creates a new identity. */
export function remember(s:Session,command:Schema['MoneyCommand'],display:Display):Pending {
 return store.remember(s,{version:1,actor_id:s.actor_id,company_id:s.company_id,request_id:command.request_id,event_id:command.event_id,document_id:command.document_id,command,display});
}
export const forget=store.forget;
export const pending=store.pending;
export function path(order:string){return '/dp/pesanan/'+order;}
