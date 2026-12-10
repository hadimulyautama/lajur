import {recoveryStore,uuid,type InvalidPending,type RecoveryScope} from '../components/exactRecovery';
import {request,quantity,type Session} from '../receiving/api';
import type {components} from '../api/sales-returns.generated';
export {ApiError,accessChanged,date,rupiah,scope} from '../receiving/api';
export type {Session,InvalidPending};
export type Schema=components['schemas'];
export type Command=Schema['SalesReturnCommand'];
export type ApplyCommand=Schema['SalesReturnApplyCommand'];
export const PREFIX='/api/v1/sales/returns';
export const call=<T>(path:string,session:Session|null,signal?:AbortSignal,body?:unknown,writing=false)=>request<T>(path,session,signal,body,writing,PREFIX);
const object=(v:unknown):v is Record<string,unknown>=>!!v&&typeof v==='object'&&!Array.isArray(v);
const keys=(v:Record<string,unknown>,required:string[],optional:string[]=[])=>required.every(k=>k in v)&&Object.keys(v).every(k=>required.includes(k)||optional.includes(k));
function day(v:unknown):v is string{
 if(typeof v!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(v)||v.startsWith('0000'))return false;
 const date=new Date(v+'T00:00:00Z');return Number.isFinite(date.getTime())&&date.toISOString().slice(0,10)===v;
}
function text(v:unknown,max:number,required:boolean,multiline=false):v is string{
 return typeof v==='string'&&v===v.trim()&&Array.from(v).length<=max&&(!required||v.length>0)&&!(multiline?/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]/:/[\x00-\x1f\x7f-\x9f]/).test(v);
}
/** Recover the exact submitted object, never regenerate IDs or infer a failed
 * Save from a timeout/404. Monetary fields and actor assertions are absent. */
export function checkedBody(raw:unknown,company:string):raw is ApplyCommand{
 if(!object(raw)||!keys(raw,['company_id','request_id','document_id','revision','action','source','reason','fingerprint','input']))return false;
 if(!uuid(company)||raw.company_id!==company||!uuid(raw.request_id)||!uuid(raw.document_id)||typeof raw.fingerprint!=='string'||!/^[0-9a-f]{64}$/.test(raw.fingerprint)||!text(raw.reason,1000,true,true))return false;
 if(!Number.isInteger(raw.revision)||(raw.revision as number)<0||(raw.revision as number)>1000000||!['create','update','delete'].includes(String(raw.action))||(raw.action==='create')!==(raw.revision===0))return false;
 const s=raw.source;
 if(!object(s)||!keys(s,['kind','document_id','version_id','revision'])||s.kind!=='unbilled_delivery'||!uuid(s.document_id)||!uuid(s.version_id)||!Number.isInteger(s.revision)||(s.revision as number)<1||(s.revision as number)>1000000)return false;
 if(new Set([raw.request_id,raw.document_id,s.document_id,s.version_id]).size!==4)return false;
 const i=raw.input;
 if(!object(i)||!keys(i,['returned_on','items'],['fiscal_evidence'])||!day(i.returned_on)||!Array.isArray(i.items)||i.items.length!==1)return false;
 for(const item of i.items){if(!object(item)||!keys(item,['source_id','quantity','destination_warehouse_id'])||!uuid(item.source_id)||!uuid(item.destination_warehouse_id)||typeof item.quantity!=='string'||quantity(item.quantity)!==item.quantity)return false;}
 if(i.fiscal_evidence!==undefined&&i.fiscal_evidence!==null){
  const e=i.fiscal_evidence;if(!object(e)||!keys(e,['reference','document_on','confirmed'])||typeof e.confirmed!=='boolean'||!text(e.reference,160,e.confirmed)||!(day(e.document_on)||!e.confirmed&&e.document_on===''))return false;
 }
 return true;
}
export type Pending={version:1;actor_id:string;company_id:string;request_id:string;document_id:string;body:string};
function valid(value:unknown,scope:RecoveryScope):value is Pending{
 if(!uuid(scope.actor_id)||!uuid(scope.company_id)||!object(value)||!keys(value,['version','actor_id','company_id','request_id','document_id','body'])||value.version!==1||value.actor_id!==scope.actor_id||value.company_id!==scope.company_id||!uuid(value.request_id)||!uuid(value.document_id)||typeof value.body!=='string'||value.body.length>65536)return false;
 try{const body:unknown=JSON.parse(value.body);return checkedBody(body,scope.company_id)&&body.request_id===value.request_id&&body.document_id===value.document_id;}catch{return false;}
}
const store=recoveryStore<Pending>('lajur-sales-return-pending:v1',valid);
export const pending=store.pending;
export const forget=store.forget;
export function remember(session:Session,command:ApplyCommand){
 return store.remember(session,{version:1,actor_id:session.actor_id,company_id:session.company_id,request_id:command.request_id,document_id:command.document_id,body:JSON.stringify(command)});
}
export function acknowledge(session:Session,value:Pending,ack:Schema['SalesReturnApplied']){
 if(!valid(value,session))throw new Error('Catatan pemulihan tidak cocok dengan perusahaan dan pengguna saat ini.');
 const body=JSON.parse(value.body)as ApplyCommand;
 if(ack.request_id!==value.request_id||ack.document_id!==value.document_id||!uuid(ack.event_id)||ack.revision!==body.revision+1||typeof ack.number!=='string'||!ack.number.trim())throw new Error('Status belum cocok dengan permintaan ini. Jangan membuat transaksi baru.');
 if(!store.forget(session))throw new Error('Simpan telah terkonfirmasi, tetapi catatan browser belum dapat dibersihkan. Tahan pengiriman baru dan periksa status kembali.');
 return ack;
}
