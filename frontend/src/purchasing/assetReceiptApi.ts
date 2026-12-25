import type{components}from'../api/purchasing.generated';
import{recoveryStore,uuid}from'../components/exactRecovery';
import{call,type Session}from'./api';
type Schema=components['schemas'];
export type Command=Schema['AssetReceiptCommand'];export type Context=Schema['AssetReceiptContext'];export type Preview=Schema['AssetReceiptPreview'];export type Applied=Schema['AssetReceiptApplied'];
export const KIND='asset_receipt_recognition' as const;
const keys=['kind','company_id','request_id','document_id','receipt_id','document_revision','receipt_revision','defaults_revision','recognized_on','unbilled_account','accounts','reference','fingerprint'].sort();
export function valid(value:unknown,scope:Session):value is Command{
 if(!value||typeof value!=='object'||Array.isArray(value))return false;const c=value as Command;
 return JSON.stringify(Object.keys(c).sort())===JSON.stringify(keys)&&c.kind===KIND&&c.company_id===scope.company_id&&[c.request_id,c.document_id,c.receipt_id].every(uuid)&&new Set([c.request_id,c.document_id,c.receipt_id]).size===3&&[c.document_revision,c.receipt_revision,c.defaults_revision].every(r=>Number.isInteger(r)&&r>0&&r<=1000000)&&typeof c.recognized_on==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(c.recognized_on)&&typeof c.unbilled_account==='string'&&c.unbilled_account.length>0&&c.unbilled_account.length<=64&&typeof c.reference==='string'&&!!c.reference.trim()&&c.reference.length<=240&&typeof c.fingerprint==='string'&&/^[a-f0-9]{64}$/.test(c.fingerprint)&&Array.isArray(c.accounts)&&c.accounts.length>0&&c.accounts.length<=40&&new Set(c.accounts.map(x=>x.line_id)).size===c.accounts.length&&c.accounts.every(x=>x&&JSON.stringify(Object.keys(x).sort())==='["asset_account","line_id"]'&&uuid(x.line_id)&&typeof x.asset_account==='string'&&x.asset_account.length>0&&x.asset_account.length<=64&&x.asset_account!==c.unbilled_account);
}
// Validation uses only the shared recovery identity, never a second user claim.
const store=recoveryStore<Command>('lajur-asset-receipt-pending',(v,s)=>valid(v,s as Session));
export const remember=store.remember,forget=store.forget,pending=store.pending;
export function ackMatches(c:Command,v:Applied){return v&&v.company_id===c.company_id&&v.document_id===c.document_id&&v.receipt_id===c.receipt_id&&v.request_id===c.request_id;}
export const context=(id:string,s:Session,signal?:AbortSignal)=>call<Context>('/sources/'+id+'?kind='+KIND,s,signal);
export const preview=(c:Command,s:Session,signal?:AbortSignal)=>call<Preview>('/preview',s,signal,c);
export const apply=(c:Command,s:Session)=>call<Applied>('/commands',s,undefined,c,true);
