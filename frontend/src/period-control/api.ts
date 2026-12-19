import {request,ApiError,type Session} from '../receiving/api';
import {recoveryStore,uuid,type InvalidPending} from '../components/exactRecovery';
import type {components} from '../api/period-control.generated';
export type Schema=components['schemas'];
export type Command=Schema['Command'];
export type {Session,InvalidPending};
export const PREFIX='/api/v1/accounting/period-control';
export const call=<T>(path:string,session:Session|null,signal?:AbortSignal,body?:unknown,writing=false)=>request<T>(path,session,signal,body,writing,PREFIX);
const store=recoveryStore<Command>('lajur-period-control-pending',(v,s):v is Command=>{
 if(!v||typeof v!=='object')return false;
 const c=v as Partial<Command>,keys=Object.keys(c);
 return keys.every(k=>['company_id','period_id','request_id','action','expected_revision','reason','closed_event_id'].includes(k))&&c.company_id===s.company_id&&uuid(c.period_id)&&uuid(c.request_id)&&c.period_id!==c.request_id&&Number.isInteger(c.expected_revision)&&Number(c.expected_revision)>=0&&Number(c.expected_revision)<=2147483646&&typeof c.reason==='string'&&c.reason===c.reason.trim()&&c.reason.length>0&&c.reason.length<=1000&&!/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/.test(c.reason)&&(c.action==='close'&&c.closed_event_id==null||c.action==='reopen'&&uuid(c.closed_event_id));
});
export const remember=store.remember,pending=store.pending,forget=store.forget;
export function knownRollback(error:unknown,c:Command){
 // The canonical DAO returns business errors only after rollback; failures after
 // commit/ACK or validation of a committed reply are unavailable/write_unknown.
 // Require a matching official request ID. Access changes never clear recovery.
 return error instanceof ApiError&&[409,422].includes(error.status)&&['validation','conflict','period_closed'].includes(error.detail.code)&&error.detail.request_id===c.request_id;
}
export function verifiedAck(a:Schema['Applied'],c:Command,s:Session){
 const e=a?.receipt,v=a?.current;
 return !!e&&!!v&&typeof a.replayed==='boolean'&&e.request_id===c.request_id&&e.period_id===c.period_id&&v.period_id===c.period_id&&v.company_id===s.company_id&&e.observed_actor_id===s.actor_id&&e.kind===c.action&&e.reason===c.reason&&e.revision===c.expected_revision+1&&v.revision>=e.revision&&e.start===v.start&&e.end===v.end&&e.after_open===(c.action==='reopen')&&e.source_close_id===(c.closed_event_id??null)&&(a.replayed||v.revision===e.revision&&v.open===e.after_open)&&uuid(e.event_id)&&/^[0-9a-f]{64}$/.test(e.evaluation_fingerprint);
}
