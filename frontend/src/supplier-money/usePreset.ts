import {useEffect} from 'react';
import {useQuery} from '@tanstack/react-query';
import {useLocation} from 'react-router-dom';
import {accessChanged,call,scope,type Schema,type Session} from './api';
/** What the source document already decides, so a form opened from it is not
 * filled in twice. The server still checks every source again on preview. */
export type Preset={supplier?:Schema['Choice'];invoice?:Schema['Invoice'];advance?:Schema['Advance'];paid?:Schema['DirectGoodsPaidAdvance'];owner?:string;supplierId?:string};
const only=<T,>(rows:T[])=>rows.length===1?rows[0]:undefined;
export function usePreset(session:Session,enabled:boolean,kind:string|undefined,access:()=>void):{loading:boolean;value?:Preset}{
 const params=new URLSearchParams(useLocation().search);
 const get=(key:string)=>params.get(key)??'';
 const supplier=get('supplier'),invoice=get('invoice'),number=get('nomor'),owner=get('owner'),dp=get('dp');
 const query=useQuery({queryKey:['supplier-money',...scope(session),'preset',kind,supplier,invoice,number,owner,dp],enabled:enabled&&!!supplier,staleTime:Infinity,refetchOnWindowFocus:false,queryFn:async({signal}):Promise<Preset>=>{
  const read=<T,>(path:string,q='')=>call<{items:T[]}>(path+'?'+new URLSearchParams({supplier_id:supplier,q,page:'1',per_page:'100'}),session,signal).then(page=>page.items);
  if(kind==='advance_refund'){
   const rows=(await read<Schema['Advance']>('/advances')).filter(row=>row.remaining_minor!=='0'&&(!owner||row.source.owner_document_id===owner));
   return {supplierId:supplier,owner,advance:dp?rows.find(row=>row.source_path.endsWith('/dp/dokumen/'+dp)):only(rows)};
  }
  const chosen=invoice?(await read<Schema['Invoice']>('/invoices',number)).find(row=>row.source.document_id===invoice):undefined;
  if(kind!=='direct_goods_allocation')return {invoice:chosen,supplier:chosen?.supplier};
  const rows=(await read<Schema['DirectGoodsPaidAdvance']>('/direct-goods-advances')).filter(row=>row.remaining_minor!=='0');
  const paid=dp?rows.find(row=>row.source.document_id===dp):only(rows);
  return {invoice:chosen,paid,supplier:chosen?.supplier??paid?.supplier};
 }});
 useEffect(()=>{if(accessChanged(query.error))access();},[query.error]);
 // A failed lookup leaves an ordinary empty form; nothing is guessed.
 return {loading:query.isLoading,value:query.data};
}
