import type {components} from '../api/advances.generated';
import {request,type Session} from '../receiving/api';
export {ApiError,accessChanged,date,scope,priceInput,priceMinor} from '../receiving/api';
export type {Session};
export function rupiah(minor:string|null){if(minor===null)return 'Belum dinilai';const raw=BigInt(minor),v=raw<0n?-raw:raw;return (raw<0n?'−':'')+'Rp'+(v/100n).toString().replace(/\B(?=(\d{3})+(?!\d))/g,'.')+','+(v%100n).toString().padStart(2,'0');}
export type Schema=components['schemas'];
export type Kind='advance'|'allocation';
export const PREFIX='/api/v1/purchasing/advances';
export const call=<T>(path:string,session:Session|null,signal?:AbortSignal,body?:unknown,writing=false)=>request<T>(path,session,signal,body,writing,PREFIX);
export type Display={order_number:string;date:string;amount_minor:string;reference:string;cash_label?:string;account_label?:string;dp_label?:string;invoice_label?:string};
export type Pending=Pick<Schema['MoneyCommand'],'request_id'|'document_id'|'event_id'>&{version:1;actor_id:string;company_id:string;command:Schema['MoneyCommand'];display:Display};
export type InvalidPending={invalid:true;message:string;request_id?:string};
const key=(s:Session)=>'lajur-advance-pending:'+s.actor_id+':'+s.company_id;
const uuid=(v:unknown):v is string=>typeof v==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(v);
function valid(p:unknown,s:Session):p is Pending{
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
/** Per-tab recovery data only. No credentials or transport capability is kept.
 * Persist the exact body BEFORE dispatch; neither an ACK loss nor reload gets a
 * new financial identity. Clear only on known ACK/rejection or terminal cancel. */
export function remember(s:Session,command:Schema['MoneyCommand'],display:Display):Pending{
 const p:Pending={version:1,actor_id:s.actor_id,company_id:s.company_id,request_id:command.request_id,event_id:command.event_id,document_id:command.document_id,command,display};
 if(!valid(p,s))throw new Error('Catatan pemulihan tidak dapat disiapkan. Tidak ada pengiriman baru.');
 try{sessionStorage.setItem(key(s),JSON.stringify(p));}catch{throw new Error('Pemulihan browser belum dapat disimpan. Isian tetap; tidak ada pengiriman baru.');}
 return p;
}
export function forget(s:Session){try{sessionStorage.removeItem(key(s));return true;}catch{return false;}}
export function pending(s:Session):Pending|InvalidPending|null{
 try{const raw=sessionStorage.getItem(key(s));if(raw===null)return null;const p:unknown=JSON.parse(raw);if(valid(p,s))return p;const request_id=p&&typeof p==='object'&&uuid((p as Pending).request_id)?(p as Pending).request_id:undefined;return {invalid:true,message:'Catatan pemulihan tidak dapat diverifikasi. Pengiriman baru ditahan agar tidak menggandakan transaksi.',request_id};}
 catch{return {invalid:true,message:'Catatan pemulihan browser belum dapat dibaca. Pengiriman baru ditahan; data server tidak diubah.'};}
}
export function path(order:string){return '/dp/pesanan/'+order;}
