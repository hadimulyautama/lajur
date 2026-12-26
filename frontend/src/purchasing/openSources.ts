import type {Schema} from './api';
import type {Page as Listed} from '../components/PagedTransactions';
type Page=Schema['PurchaseSourcePage'];
type Read=(page:number,size:number)=>Promise<Page>;
const BATCH=20;
/** Sources that still have something left to bill, return or refund, newest
 * first. The official reader judges each one, which costs time per source, so reading stops once a page is full
 * and a next page continues where the last one stopped. `finished` lists the opposite set, for reading only. */
export function openSources(offered:(source:Page['items'][number])=>boolean=()=>true,finished=false){
 let query='',rows:Page['items']=[],next=1,done=false;
 return async(q:string,page:number,size:number,read:Read):Promise<Listed<Page['items'][number]>>=>{
  if(page===1||q!==query){query=q;rows=[];next=1;done=false;}
  // Local until the read succeeds: a cancelled request must not skip a batch.
  let found=rows,at=next,end=done;
  while(!end&&found.length<=page*size){
   const batch=await read(at,BATCH);
   const seen=new Set(found.map(v=>v.document_id));
   found=[...found,...batch.items.filter(v=>v.can_create!==finished&&offered(v)&&!seen.has(v.document_id))];
   at++;end=!batch.pagination.more;
  }
  if(q===query){rows=found;next=at;done=end;}
  return {items:found.slice((page-1)*size,page*size),pagination:{page,per_page:size,more:found.length>page*size,total:end?found.length:null}};
 };
}
