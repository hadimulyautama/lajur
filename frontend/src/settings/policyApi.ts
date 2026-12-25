import type {components} from '../api/supplier-money-generated';
import {call,type Session} from '../supplier-money/api';
import {recoveryStore,uuid,type RecoveryScope} from '../components/exactRecovery';
export type Policy=components['schemas']['PurchasingPolicy'];
export type Command=components['schemas']['PurchasingPolicyCommand'];
export type Receipt=components['schemas']['PurchasingPolicyReceipt'];
export type Status=components['schemas']['PurchasingPolicyStatus'];
export type Pending={version:1;actor_id:string;company_id:string;request_id:string;command:Command};
const keys=(v:unknown,n:string[]):v is Record<string,unknown>=>!!v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===n.length&&n.every(k=>Object.hasOwn(v,k));
const revision=(v:unknown,max=1000000):v is number=>typeof v==='number'&&Number.isInteger(v)&&v>=0&&v<=max;
const reason=(v:unknown):v is string=>typeof v==='string'&&v===v.trim()&&v.length>0&&v.length<=240&&!/[\u0000-\u001f\u007f-\u009f]/.test(v);
function validPending(v:unknown,s:RecoveryScope):v is Pending{
 if(!keys(v,['version','actor_id','company_id','request_id','command'])||v.version!==1||v.actor_id!==s.actor_id||v.company_id!==s.company_id||!uuid(v.request_id)||v.request_id===s.actor_id||v.request_id===s.company_id)return false;
 const c=v.command;
 return keys(c,['company_id','request_id','kind','base_revision','order_required','reason'])&&c.company_id===s.company_id&&c.request_id===v.request_id&&c.kind==='purchase_policy'&&revision(c.base_revision,999999)&&typeof c.order_required==='boolean'&&reason(c.reason);
}
const store=recoveryStore<Pending>('lajur-purchase-policy-pending',validPending);
export const pendingPolicy=store.pending;
export const forgetPolicy=store.forget;
export function rememberPolicy(s:Session,c:Command):Pending{return store.remember(s,{version:1,actor_id:s.actor_id,company_id:s.company_id,request_id:c.request_id,command:c});}
export function checkedPolicy(v:unknown,s:Session):Policy{
 if(!keys(v,['company_id','revision','order_required','can_edit','applies_to'])||v.company_id!==s.company_id||!revision(v.revision)||typeof v.order_required!=='boolean'||v.can_edit!==true||v.applies_to!=='new_purchases_and_postings')throw new Error('Pengaturan tidak dapat diverifikasi untuk perusahaan ini.');
 return v as Policy;
}
export function checkedReceipt(v:unknown,s:Session,k:string):Receipt{
 if(!keys(v,['company_id','revision','order_required','can_edit','applies_to','request_id','committed_revision','replayed'])||v.request_id!==k||!revision(v.committed_revision)||v.committed_revision===0||typeof v.replayed!=='boolean')throw new Error('Bukti Simpan tidak sesuai. Permintaan yang sama tetap dipertahankan.');
 checkedPolicy({company_id:v.company_id,revision:v.revision,order_required:v.order_required,can_edit:v.can_edit,applies_to:v.applies_to},s);
 if(Number(v.committed_revision)>Number(v.revision))throw new Error('Urutan bukti pengaturan tidak dapat diverifikasi.');
 return v as Receipt;
}
export const fromReceipt=(r:Receipt):Policy=>({company_id:r.company_id,revision:r.revision,order_required:r.order_required,can_edit:r.can_edit,applies_to:r.applies_to});
export async function readPolicy(s:Session,signal?:AbortSignal){return checkedPolicy(await call<unknown>('/purchase-policy',s,signal),s);}
export async function savePolicy(s:Session,p:Pending){if(!validPending(p,s))throw new Error('Catatan Simpan tidak dapat diverifikasi. Tidak ada pengiriman baru.');return checkedReceipt(await call<unknown>('/commands',s,undefined,p.command,true),s,p.request_id);}
export async function policyStatus(s:Session,k:string):Promise<Status>{
 if(!uuid(k))throw new Error('Identitas permintaan tidak sah.');
 const v=await call<unknown>('/purchase-policy/requests/'+k,s);
 if(keys(v,['status','policy'])&&v.status==='not_found')return {status:'not_found',policy:checkedPolicy(v.policy,s)};
 if(keys(v,['status','receipt'])&&v.status==='committed')return {status:'committed',receipt:checkedReceipt(v.receipt,s,k)};
 throw new Error('Status permintaan belum dapat diverifikasi.');
}
