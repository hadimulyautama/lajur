import type {components} from '../api/supplier-money-generated';
import {call,type Session} from '../supplier-money/api';
import {recoveryStore,uuid,type RecoveryScope} from '../components/exactRecovery';
export type Command=components['schemas']['PurchasingDefaultsCommand'];
export type Receipt=components['schemas']['PurchasingDefaultsReceipt'];
export type Defaults=components['schemas']['PurchaseDefaultsReply'];
export type Pending={version:1;actor_id:string;company_id:string;request_id:string;command:Command};
const keys=(v:unknown,n:string[]):v is Record<string,unknown>=>!!v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===n.length&&n.every(k=>Object.hasOwn(v,k));
const revision=(v:unknown,min=0):v is number=>typeof v==='number'&&Number.isInteger(v)&&v>=min&&v<=1000000;
const text=(v:unknown,max:number):v is string=>typeof v==='string'&&v.length>0&&v.length<=max&&v===v.trim()&&!/[\u0000-\u001f\u007f-\u009f]/.test(v);
function valid(v:unknown,s:RecoveryScope):v is Pending {
 if(!keys(v,['version','actor_id','company_id','request_id','command'])||v.version!==1||v.actor_id!==s.actor_id||v.company_id!==s.company_id||!uuid(v.request_id)||[s.actor_id,s.company_id].includes(v.request_id))return false;
 const c=v.command;
 return keys(c,['company_id','request_id','kind','base_revision','advance_account','payable_account','reason'])&&c.company_id===s.company_id&&c.request_id===v.request_id&&c.kind==='purchase_defaults'&&revision(c.base_revision)&&c.base_revision<1000000&&text(c.advance_account,80)&&text(c.payable_account,80)&&c.advance_account!==c.payable_account&&text(c.reason,240);
}
const store=recoveryStore<Pending>('lajur-purchase-defaults-pending',valid);
export const pendingDefaults=store.pending;
export const forgetDefaults=store.forget;
export function rememberDefaults(s:Session,command:Command){return store.remember(s,{version:1,actor_id:s.actor_id,company_id:s.company_id,request_id:command.request_id,command});}
export function checkedDefaults(v:unknown,s:Session):Defaults {
 if(!keys(v,['purchase_defaults','purchase_defaults_issue']))throw new Error('Pemetaan akun belum dapat diverifikasi.');
 if(v.purchase_defaults===null&&['setup_required','invalid'].includes(String(v.purchase_defaults_issue)))return v as Defaults;
 const p=v.purchase_defaults;
 const choice=(x:unknown)=>!!x&&typeof x==='object'&&!Array.isArray(x)&&text((x as {value?:unknown}).value,80)&&typeof (x as {label?:unknown}).label==='string';
 if(v.purchase_defaults_issue!==null||!keys(p,['company_id','revision','advance_account','payable_account'])||p.company_id!==s.company_id||!revision(p.revision,1)||!choice(p.advance_account)||!choice(p.payable_account)||(p.advance_account as {value:string}).value===(p.payable_account as {value:string}).value)throw new Error('Pemetaan akun tidak sesuai dengan perusahaan pada sesi.');
 return v as Defaults;
}
export async function readDefaults(s:Session,signal?:AbortSignal){return checkedDefaults(await call<unknown>('/purchase-defaults',s,signal),s);}
export async function saveDefaults(s:Session,p:Pending):Promise<Receipt>{
 if(!valid(p,s))throw new Error('Catatan pemetaan tidak dapat diverifikasi. Tidak ada pengiriman baru.');
 const r=await call<unknown>('/commands',s,undefined,p.command,true);
 if(!keys(r,['company_id','request_id','revision'])||r.company_id!==s.company_id||r.request_id!==p.request_id||r.revision!==p.command.base_revision+1)throw new Error('Bukti Simpan pemetaan tidak sesuai. Pertahankan permintaan yang sama.');
 return r as Receipt;
}
