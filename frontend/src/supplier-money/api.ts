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
export type LegacyWriteCommand=Exclude<WriteCommand,{kind:'direct_goods_advance'|'direct_goods_allocation'}>;
export type LegacyPending=Omit<Pending,'command'>&{command:LegacyWriteCommand};
export function isLegacyPending(value:Pending):value is LegacyPending {
 return value.command.kind!=='direct_goods_advance'&&value.command.kind!=='direct_goods_allocation';
}
const exactKeys=(value:unknown,names:readonly string[]):value is Record<string,unknown>=>{
 if(value===null||typeof value!=='object'||Array.isArray(value))return false;
 const keys=Object.keys(value);return keys.length===names.length&&names.every(k=>Object.hasOwn(value,k));
};
const sourceVersion=(value:unknown,owned:readonly string[],invoiceSource=false):boolean=>{
 const keys=invoiceSource?['scope','document_id','version_id','revision']:['document_id','version_id','revision'];
 if(!exactKeys(value,keys))return false;
 return(!invoiceSource||value.scope==='direct_goods')&&uuid(value.document_id)&&uuid(value.version_id)
  &&!owned.includes(value.document_id)&&!owned.includes(value.version_id)
  &&Number.isInteger(value.revision)&&Number(value.revision)>0&&Number(value.revision)<=1000000;
};
function validDirectGoodsCommand(c:Extract<WriteCommand,{kind:'direct_goods_advance'|'direct_goods_allocation'}>):boolean{
 if(!exactKeys(c,['company_id','request_id','event_id','document_id','revision','kind','action','reason','fingerprint','input'])
 ||c.action!=='create'||c.revision!==0||typeof c.reason!=='string'||c.reason.length>240)return false;
 const owned=[c.request_id,c.event_id,c.document_id];
 if(c.kind==='direct_goods_advance'){
  const i=c.input;
  if(!exactKeys(i,['supplier_id','date','amount_minor','cash_account','reference','default_revision']))return false;
  return uuid(i.supplier_id)&&!owned.includes(i.supplier_id)&&typeof i.date==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(i.date)
   &&positive(i.amount_minor)&&typeof i.reference==='string'&&!!i.reference.trim()&&i.reference.length<=240
   &&typeof i.cash_account==='string'&&!!i.cash_account.trim()&&i.cash_account.length<=240
   &&Number.isInteger(i.default_revision)&&Number(i.default_revision)>0&&Number(i.default_revision)<=1000000;
 }
 const i=c.input;
 if(!exactKeys(i,['advance','invoice','date','amount_minor','reference']))return false;
 return sourceVersion(i.advance,owned)&&sourceVersion(i.invoice,owned,true)
  &&typeof i.date==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(i.date)&&positive(i.amount_minor)
  &&typeof i.reference==='string'&&!!i.reference.trim()&&i.reference.length<=240;
}

export const PREFIX='/api/v1/purchasing/supplier-money';
export const call=<T>(path:string,session:Session|null,signal?:AbortSignal,body?:unknown,writing=false)=>request<T>(path,session,signal,body,writing,PREFIX);
export type Display={label:string;date:string;amount_minor:string;reference:string};
export type Pending={version:1;actor_id:string;company_id:string;request_id:string;event_id:string;document_id:string;command:WriteCommand;display:Display};
const positive=(v:unknown):v is string=>typeof v==='string'&&/^[1-9][0-9]{0,14}$/.test(v)&&BigInt(v)<=100000000000000n;
const invoice=(v:Schema['InvoiceSource'])=>v&&['direct_goods','receipt_invoice','asset_purchase'].includes(v.scope)&&uuid(v.document_id)&&uuid(v.version_id)&&Number.isInteger(v.revision)&&v.revision>0&&v.revision<=1000000;
function valid(p:unknown,s:RecoveryScope):p is Pending {
 if(!p||typeof p!=='object')return false;const v=p as Pending,c=v.command;
 if(v.version!==1||v.actor_id!==s.actor_id||v.company_id!==s.company_id||![v.request_id,v.event_id,v.document_id].every(uuid)||!c||c.company_id!==s.company_id||c.request_id!==v.request_id||c.event_id!==v.event_id||c.document_id!==v.document_id)return false;
 if(!['advance_refund','batch_payment','single_payment','direct_goods_advance','direct_goods_allocation'].includes(c.kind)||!['create','update','delete'].includes(c.action)||!Number.isInteger(c.revision)||c.revision<0||c.revision>1000000||(c.action==='create')!==(c.revision===0)||typeof c.reason!=='string'||typeof c.fingerprint!=='string'||!/^[0-9a-f]{64}$/.test(c.fingerprint))return false;
 if(new Set([c.request_id,c.event_id,c.document_id]).size!==3)return false;
 if(c.kind==='single_payment'&&String(c.action)==='create')return false;
 if(c.kind==='direct_goods_advance'||c.kind==='direct_goods_allocation'){if(!validDirectGoodsCommand(c))return false;}
 else if(c.action==='delete'){if(c.input!==null&&c.input!==undefined)return false;}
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
