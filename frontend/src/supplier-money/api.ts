import type {components} from '../api/supplier-money-generated';
import {request,type Session} from '../receiving/api';
import {recoveryStore,uuid,type RecoveryScope} from '../components/exactRecovery';
export {ApiError,accessChanged,date,scope,priceInput,priceMinor} from '../receiving/api';
export {rupiah} from '../components/money';
export type {Session};
export type {InvalidPending} from '../components/exactRecovery';
export type Schema=components['schemas'];
export type Command=Schema['SupplierMoneyCommand'];
export type WriteCommand=Schema['WriteSupplierMoneyCommand'];
export const PREFIX='/api/v1/purchasing/supplier-money';
export const call=<T>(path:string,session:Session|null,signal?:AbortSignal,body?:unknown,writing=false)=>request<T>(path,session,signal,body,writing,PREFIX);
export type Display={label:string;date:string;amount_minor:string;reference:string};
export type Pending={version:1;actor_id:string;company_id:string;request_id:string;event_id:string;document_id:string;command:WriteCommand;display:Display};
const positive=(v:unknown):v is string=>typeof v==='string'&&/^[1-9][0-9]{0,14}$/.test(v)&&BigInt(v)<=100000000000000n;
const invoice=(v:Schema['InvoiceSource'])=>v&&['direct_goods','receipt_invoice','asset_purchase'].includes(v.scope)&&uuid(v.document_id)&&uuid(v.version_id)&&Number.isInteger(v.revision)&&v.revision>0&&v.revision<=1000000;
function valid(p:unknown,s:RecoveryScope):p is Pending {
 if(!p||typeof p!=='object')return false;const v=p as Pending,c=v.command;
 if(v.version!==1||v.actor_id!==s.actor_id||v.company_id!==s.company_id||![v.request_id,v.event_id,v.document_id].every(uuid)||!c||c.company_id!==s.company_id||c.request_id!==v.request_id||c.event_id!==v.event_id||c.document_id!==v.document_id)return false;
 if(!['advance_refund','batch_payment','single_payment'].includes(c.kind)||!['create','update','delete'].includes(c.action)||!Number.isInteger(c.revision)||c.revision<0||c.revision>1000000||(c.action==='create')!==(c.revision===0)||typeof c.reason!=='string'||typeof c.fingerprint!=='string'||!/^[0-9a-f]{64}$/.test(c.fingerprint))return false;
 if(new Set([c.request_id,c.event_id,c.document_id]).size!==3)return false;
 if(c.kind==='single_payment'&&String(c.action)==='create')return false;
 if(c.action==='delete'){if(c.input!==null&&c.input!==undefined)return false;}
 else {
  const i=c.input;if(!i||typeof i.date!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(i.date)||!positive(i.amount_minor)||typeof i.reference!=='string'||c.kind!=='single_payment'&&!i.reference.trim()||typeof i.cash_account!=='string'||!i.cash_account)return false;
  if(c.kind==='advance_refund') {const a=c.input.source;if(!a||!['goods_order','asset_purchase','legacy_acquisition'].includes(a.scope)||!uuid(a.owner_document_id)||!uuid(a.advance_event_id))return false;}
  else {const i=c.input;if(!uuid(i.supplier_id)||!Array.isArray(i.allocations)||!i.allocations.length||i.allocations.length>100||c.kind==='single_payment'&&i.allocations.length!==1||i.allocations.some(a=>!invoice(a.source)||!positive(a.amount_minor))||new Set(i.allocations.map(a=>a.source.document_id)).size!==i.allocations.length||i.allocations.reduce((n,a)=>n+BigInt(a.amount_minor),0n)!==BigInt(i.amount_minor))return false;}
 }
 const d=v.display;
 if(!d||typeof d.label!=='string'||typeof d.date!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(d.date)||!positive(d.amount_minor)||typeof d.reference!=='string')return false;
 if(c.input&&(d.date!==c.input.date||d.amount_minor!==c.input.amount_minor||d.reference!==c.input.reference))return false;
 return true;
}
const store=recoveryStore<Pending>('lajur-supplier-money-pending',valid);
export function remember(s:Session,command:WriteCommand,display:Display):Pending {
 return store.remember(s,{version:1,actor_id:s.actor_id,company_id:s.company_id,request_id:command.request_id,event_id:command.event_id,document_id:command.document_id,command,display});
}
export const pending=store.pending;
export const forget=store.forget;
