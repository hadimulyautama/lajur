import {useEffect} from 'react';
import {useQueryClient} from '@tanstack/react-query';
import {documentStage,type NavigationIdentity} from './purchase-stage';
const uuid='([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})';
const documentPath=new RegExp('^/dokumen/'+uuid+'$'),formPath=new RegExp('^/baru/(return|refund)/'+uuid+'$');
type Detail={document?:{document_id?:string;kind?:unknown}};
const keyOf=(s:NavigationIdentity)=>'lajur.purchase-kind.v1:'+s.actor_id+':'+s.company_id;
function stored(key:string):[string,string][]{
 try{const raw:unknown=JSON.parse(sessionStorage.getItem(key)??'[]');return Array.isArray(raw)?raw.filter((x):x is [string,string]=>Array.isArray(x)&&typeof x[0]==='string'&&documentStage(x[1])!==null):[];}catch{return [];}
}
/** The kind this document already had, for Kembali only. It never marks a tab or
 * grants an action: while a read is pending or has failed, the page must still
 * return to the list its content belongs to.
 */
export function useKnownKind(session:NavigationIdentity,pathname:string,current:unknown):unknown{
 const client=useQueryClient(),key=keyOf(session),id=documentPath.exec(pathname)?.[1],form=formPath.exec(pathname);
 const cached=id?client.getQueryData<Detail>(['purchasing',session.actor_id,session.company_id,'document',id])?.document:undefined;
 const seen=current??(cached?.document_id===id?cached?.kind:undefined);
 // A return is written against a bill, a refund against a return.
 const target=form?form[2]:id,kind=form?form[1]==='return'?'invoice':'return':seen;
 useEffect(()=>{
  if(!target||typeof kind!=='string'||documentStage(kind)===null)return;
  try{sessionStorage.setItem(key,JSON.stringify([[target,kind],...stored(key).filter(x=>x[0]!==target)].slice(0,40)));}catch{/* storage unavailable */}
 },[key,target,kind]);
 return seen??(id?stored(key).find(x=>x[0]===id)?.[1]:undefined);
}
