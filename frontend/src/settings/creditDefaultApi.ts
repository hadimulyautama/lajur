import type {components} from '../api/supplier-money-generated';
import {call,type Session} from '../supplier-money/api';
import {recoveryStore,uuid,type RecoveryScope} from '../components/exactRecovery';
export type CreditCommand=components['schemas']['SupplierCreditDefaultCommand'];
export type CreditDefault=components['schemas']['SupplierCreditDefault'];
export type CreditPending={version:1;actor_id:string;company_id:string;request_id:string;command:CreditCommand};
const keys=(v:unknown,n:string[]):v is Record<string,unknown>=>!!v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===n.length&&n.every(k=>Object.hasOwn(v,k));
const revision=(v:unknown,min=0):v is number=>typeof v==='number'&&Number.isInteger(v)&&v>=min&&v<=1000000;
const text=(v:unknown,max:number):v is string=>typeof v==='string'&&v.length>0&&v.length<=max&&v===v.trim()&&!/[\u0000-\u001f\u007f-\u009f]/.test(v);
function valid(v:unknown,s:RecoveryScope):v is CreditPending {
 if(!keys(v,['version','actor_id','company_id','request_id','command'])||v.version!==1||v.actor_id!==s.actor_id||v.company_id!==s.company_id||!uuid(v.request_id)||[s.actor_id,s.company_id].includes(v.request_id))return false;
 const c=v.command;
 return keys(c,['company_id','request_id','kind','base_revision','credit_account','reason'])&&c.company_id===s.company_id&&c.request_id===v.request_id&&c.kind==='supplier_credit_default'&&revision(c.base_revision)&&c.base_revision<1000000&&text(c.credit_account,64)&&text(c.reason,240);
}
const store=recoveryStore<CreditPending>('lajur-supplier-credit-default-pending',valid);
export const pendingCredit=store.pending;
export const forgetCredit=store.forget;
export function rememberCredit(s:Session,command:CreditCommand){return store.remember(s,{version:1,actor_id:s.actor_id,company_id:s.company_id,request_id:command.request_id,command});}
/** What the return form tells the operator; it never picks an account instead. */
export const creditIssue:Record<NonNullable<CreditDefault['issue']>,string>={
 setup_required:'Akun kredit pemasok belum diatur. Admin perlu mengaturnya sekali di Pengaturan. Untuk retur ini, pilih akunnya di bawah.',
 inactive:'Akun kredit pemasok di Pengaturan sudah nonaktif. Admin perlu memilih akun lain di Pengaturan. Untuk retur ini, pilih akunnya di bawah.',
 invalid:'Akun kredit pemasok di Pengaturan tidak memenuhi syarat untuk retur. Admin perlu memilih akun lain di Pengaturan. Untuk retur ini, pilih akunnya di bawah.',
};
export function checkedCredit(v:unknown,s:Session):CreditDefault {
 const choice=(x:unknown)=>keys(x,['value','label'])&&text(x.value,64)&&typeof x.label==='string';
 if(!keys(v,['company_id','revision','account','valid','issue'])||v.company_id!==s.company_id||!revision(v.revision)||typeof v.valid!=='boolean'||v.valid!==(v.issue===null)||(v.revision===0)!==(v.issue==='setup_required')||!(v.issue===null||Object.hasOwn(creditIssue,String(v.issue)))||(v.revision===0?v.account!==null||v.valid:!choice(v.account)))throw new Error('Akun kredit pemasok belum dapat diverifikasi.');
 return v as CreditDefault;
}
export async function readCredit(s:Session,signal?:AbortSignal){return checkedCredit(await call<unknown>('/supplier-credit-default',s,signal),s);}
export async function saveCredit(s:Session,p:CreditPending):Promise<void>{
 if(!valid(p,s))throw new Error('Catatan akun kredit tidak dapat diverifikasi. Tidak ada pengiriman baru.');
 const r=await call<unknown>('/commands',s,undefined,p.command,true);
 if(!keys(r,['company_id','request_id','revision'])||r.company_id!==s.company_id||r.request_id!==p.request_id||r.revision!==p.command.base_revision+1)throw new Error('Bukti Simpan akun kredit tidak sesuai. Pertahankan permintaan yang sama.');
}
