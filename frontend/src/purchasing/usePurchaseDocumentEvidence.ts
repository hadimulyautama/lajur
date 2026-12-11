import {useCallback,useRef,useSyncExternalStore} from 'react';
import {hashKey,useQueryClient} from '@tanstack/react-query';
import type {NavigationIdentity,DocumentEvidence} from './purchase-stage';

// Read-only subset of the existing PurchaseDetail cache value.
type Snapshot={summary:{document_id:string;kind:unknown};document:{document_id:string;kind:unknown}};

export function usePurchaseDocumentEvidence(identity:NavigationIdentity,id:string|undefined,queryKey:readonly unknown[]):DocumentEvidence|undefined{
  const client=useQueryClient(),cache=client.getQueryCache(),hash=hashKey(queryKey);
  const read=useCallback(()=>client.getQueryState<Snapshot>(queryKey),[client,hash]);
  const subscribe=useCallback((notify:()=>void)=>cache.subscribe(event=>{if(event.query.queryHash===hash)notify();}),[cache,hash]);
  const state=useSyncExternalStore(subscribe,read,read);
  const query=cache.find({queryKey,exact:true});
  const initial=useRef({hash,query,count:state?.dataUpdateCount??0});
  if(initial.current.hash!==hash)initial.current={hash,query,count:state?.dataUpdateCount??0};
  const bound=!!id&&queryKey.length===5&&queryKey[0]==='purchasing'&&queryKey[1]===identity.actor_id&&queryKey[2]===identity.company_id&&queryKey[3]==='document'&&queryKey[4]===id;
  // A pre-existing cache entry alone is not evidence of a successful current
  // visit. The existing Detail/Editor observer must complete its normal read.
  const fresh=!!state&&state.dataUpdateCount>(query===initial.current.query?initial.current.count:0);
  const data=bound&&fresh&&state?.fetchStatus==='idle'&&state.status==='success'?state.data:undefined;
  if(!id||!data||data.summary.document_id!==id||data.document.document_id!==id||data.summary.kind!==data.document.kind)return;
  return {...identity,document_id:id,kind:data.summary.kind};
}
