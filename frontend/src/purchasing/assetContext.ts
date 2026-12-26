import {useCallback,useSyncExternalStore} from 'react';
import {hashKey,useQueryClient} from '@tanstack/react-query';
import type {NavigationIdentity} from './purchase-stage';
const uuid='[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}';
const assetPath=new RegExp('^/pembelian-aset/(?:dokumen/)?'+uuid+'(?:[?#]|$)');
const receiptPath=new RegExp('^/baru/asset_receipt/'+uuid+'$');
const paymentPath=new RegExp('^/uangsupplier/dokumen/('+uuid+')(?:/(?:ubah|hapus))?$');
export type AssetStage='penerimaan'|'tagihan';
type Payment={summary:{document_id:string;kind:string};sources:{source_path:string}[]};
/** What the payment's own detail names as its source. Reads the cache only, never fetches. */
export function usePaymentSources(session:NavigationIdentity,pathname:string):Payment|undefined{
 const id=paymentPath.exec(pathname)?.[1],client=useQueryClient(),cache=client.getQueryCache();
 const queryKey=['supplier-money',session.actor_id,session.company_id,'document',id],hash=hashKey(queryKey);
 const read=useCallback(()=>client.getQueryData<Payment>(queryKey),[client,hash]);
 const subscribe=useCallback((notify:()=>void)=>cache.subscribe(event=>{if(event.query.queryHash===hash)notify();}),[cache,hash]);
 const data=useSyncExternalStore(subscribe,read,read);
 return id&&data?.summary.document_id===id?data:undefined;
}
/** Which asset tab a shared page belongs to. The payment's own sources decide;
 * the validated origin only fills in while they load, or when a batch mixes both.
 */
export function assetStage(pathname:string,origin:string|undefined,payment?:Payment):AssetStage|null{
 if(receiptPath.test(pathname))return 'penerimaan';
 const from=!!origin&&assetPath.test(origin),assets=payment?.sources.filter(v=>assetPath.test(v.source_path)).length??0;
 const known=!!payment?.sources.length;
 return (known&&assets===payment!.sources.length||from&&(!known||assets>0))?'tagihan':null;
}
