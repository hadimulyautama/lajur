import {LoadingStatus} from './LoadingStatus';
import {Fragment,useId,useEffect,useLayoutEffect,useRef,useState,type ReactNode} from 'react';
import {useInfiniteQuery} from '@tanstack/react-query';
import {Link,useSearchParams,useLocation} from 'react-router-dom';
import {rememberListOrigin} from './listOrigin';
import {date,rupiah,accessChanged} from '../receiving/api';
import './paged-transactions.scss';
export type Page<T>={items:T[];pagination:{page:number;per_page:number;more:boolean;total:number|null}};
export type TransactionRow={id:string;date:string;name:string;number:string;amount:string;status:string;hint?:string;to?:string;href?:string;disabledReason?:string;amountText?:string;
 /** The document this row came from, beside the row's own link. */
 source?:{label:string;to?:string;href?:string}};
/** Desktop columns for a list that shows more than party, date, status and amount. */
export type Column<T>={label:string;cell:(value:T)=>ReactNode;amount?:boolean};
type Props<T>={identity:readonly string[];title:string;description:string;titleRole?:'page'|'section';action?:ReactNode;filters?:ReactNode;empty:string;load:(q:string,page:number,size:number,signal:AbortSignal)=>Promise<Page<T>>;row:(value:T)=>TransactionRow;onAccessLost:()=>void;searchLabel?:string;partyLabel?:string;columns?:Column<T>[];monthly?:boolean;unit?:string};
export function useMobileList(){
 const[mobile,setMobile]=useState(()=>matchMedia('(max-width:760px)').matches);
 useEffect(()=>{const media=matchMedia('(max-width:760px)');const changed=()=>setMobile(media.matches);media.addEventListener('change',changed);return()=>media.removeEventListener('change',changed);},[]);
 return mobile;
}
export function useAppendObserver(enabled:boolean,more:boolean,busy:boolean,failed:boolean,load:()=>void){
 const sentinel=useRef<HTMLDivElement>(null);
 useEffect(()=>{if(!enabled||!sentinel.current||!('IntersectionObserver'in window))return;const observer=new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)&&more&&!busy&&!failed)load();},{rootMargin:'120px'});observer.observe(sentinel.current);return()=>observer.disconnect();},[enabled,more,busy,failed,load]);
 return sentinel;
}
export function PagedTransactions<T>({identity,title,description,titleRole='section',action,filters,empty,load,row,onAccessLost,searchLabel='Cari nomor atau pemasok',partyLabel='Pemasok / nomor',columns,monthly=true,unit='transaksi'}:Props<T>){
 const headingId=useId();
 const location=useLocation();
 const[params,setParams]=useSearchParams();const q=params.get('q')??'';const requestedSize=Number(params.get('per_page')??20);const size=[10,20,50,100].includes(requestedSize)?requestedSize:20;
 const rawPage=Number(params.get('page')??1);const page=Number.isInteger(rawPage)&&rawPage>=1&&rawPage<=10000?rawPage:1;
 const[search,setSearch]=useState(q);useEffect(()=>setSearch(q),[q]);const mobile=useMobileList();
 const query=useInfiniteQuery({queryKey:['purchase-list',...identity,q,size,mobile?'append':page],initialPageParam:mobile?1:page,queryFn:({pageParam,signal})=>load(q,pageParam,size,signal),getNextPageParam:last=>last.pagination.more?last.pagination.page+1:undefined});
 const values=new Map<string,TransactionRow>(),sources=new Map<string,T>();for(const p of query.data?.pages??[])for(const value of p.items){const r=row(value);values.set(r.id,r);sources.set(r.id,value);}const items=[...values.values()];
 const last=query.data?.pages.at(-1)?.pagination;const container=useRef<HTMLDivElement>(null),searchInput=useRef<HTMLInputElement>(null),fetching=useRef(false);
 const returnCancelled=useRef(false);
 // A return intent must never override a choice made while the list is loading.
 useLayoutEffect(()=>{
  const cancel=()=>{returnCancelled.current=true;};
  const focused=(event:FocusEvent)=>{if(event.target!==document.body&&event.target!==document.getElementById('main-content'))cancel();};
  document.addEventListener('pointerdown',cancel,true);document.addEventListener('keydown',cancel,true);document.addEventListener('focusin',focused,true);
  return()=>{document.removeEventListener('pointerdown',cancel,true);document.removeEventListener('keydown',cancel,true);document.removeEventListener('focusin',focused,true);};
 },[]);
 const positionKey='lajur-list-position:'+identity.join(':')+'?'+params.toString();const restored=useRef('');
 const scrollTarget=()=>{let node=container.current?.parentElement;while(node){if(/auto|scroll/.test(getComputedStyle(node).overflowY)&&node.scrollHeight>node.clientHeight)return node;node=node.parentElement;}return document.scrollingElement as HTMLElement|null;};
 const remembered=()=>{try{const v=JSON.parse(sessionStorage.getItem(positionKey)??'null')as{y:number;anchor:string;top:number;pages:number}|null;return v&&Number.isFinite(v.y)&&v.y>=0&&Number.isFinite(v.top)&&typeof v.anchor==='string'&&v.anchor.length<=128&&Number.isInteger(v.pages)&&v.pages>=1&&v.pages<=20?v:null;}catch{return null;}};
 const savePosition=(id:string)=>{const card=[...(container.current?.querySelectorAll<HTMLElement>('[data-transaction-id]')??[])].find(n=>n.dataset.transactionId===id);try{sessionStorage.setItem(positionKey,JSON.stringify({y:scrollTarget()?.scrollTop??0,anchor:id,top:card?.getBoundingClientRect().top??0,pages:query.data?.pages.length??1}));}catch{/* optional navigation state */}};
 const more=async()=>{if(fetching.current||query.isFetching||!query.hasNextPage||query.isError)return;fetching.current=true;try{await query.fetchNextPage({cancelRefetch:false});}finally{fetching.current=false;}};
 useLayoutEffect(()=>{
  if((!query.data&&!query.error)||query.isFetching||restored.current===positionKey)return;const saved=remembered();
  if(mobile&&saved&&query.data&&(query.data.pages.length<saved.pages)&&query.hasNextPage){void more();return;}
  if(!saved){restored.current=positionKey;return;}
  // Parent route layout effects finish before this frame. Cancel an obsolete
  // frame on a refetch, route change or unmount, and complete only once rendered.
  const frame=requestAnimationFrame(()=>{
   restored.current=positionKey;if(returnCancelled.current)return;
   const anchor=[...(container.current?.querySelectorAll<HTMLElement>('[data-transaction-id]')??[])].find(n=>n.dataset.transactionId===saved.anchor);
   const link=anchor?.querySelector<HTMLElement>('a[href]');const target=scrollTarget();
   (link??searchInput.current)?.focus({preventScroll:true});
   if(link&&anchor&&target){
    target.scrollTo({top:target.scrollTop+anchor.getBoundingClientRect().top-saved.top,behavior:'instant'});
    // A remembered keyboard position may lie outside another scroll ancestor.
    // Keep it visible using the existing focus scroll margin, without a new jump.
    link.scrollIntoView({block:'nearest',inline:'nearest',behavior:'instant'});
   }else searchInput.current?.scrollIntoView({block:'nearest',inline:'nearest'});
  });
  return()=>cancelAnimationFrame(frame);
 },[query.data,query.error,query.isFetching,positionKey,mobile]);
 const sentinel=useAppendObserver(mobile,!!query.hasNextPage,query.isFetching,query.isError,()=>void more());
 useEffect(()=>{if(accessChanged(query.error))onAccessLost();},[query.error]);
 const change=(next:Record<string,string>)=>{setParams({...Object.fromEntries(params),...next});restored.current='';scrollTarget()?.scrollTo({top:0,behavior:'instant'});};
 const link=(r:TransactionRow,children:ReactNode)=>r.to?<Link to={r.to} state={{returnTo:location.pathname+location.search,parent:location.state??undefined}} onClick={()=>savePosition(r.id)}>{children}</Link>:r.href?<a href={r.href} onClick={()=>savePosition(r.id)}>{children}</a>:<div aria-disabled="true">{children}{r.disabledReason&&<small>{r.disabledReason}</small>}</div>;
 const source=(r:TransactionRow)=>r.source&&(r.source.to?<Link className="transaction-source" to={r.source.to} state={{returnTo:location.pathname+location.search,parent:location.state??undefined}} onClick={()=>savePosition(r.id)}>{r.source.label}</Link>:<a className="transaction-source" href={r.source.href} onClick={e=>{savePosition(r.id);rememberListOrigin(e.currentTarget);}}>{r.source.label}</a>);
 const error=(e:unknown)=>e instanceof Error?e.message:'Data belum dapat dimuat.';
 return <section className="transaction-workspace" aria-labelledby={headingId}><div className="receiving-heading"><div><h2 id={headingId} className={titleRole==='page'?'transaction-page-title':undefined}>{title}</h2><p>{description}</p></div>{action&&<div className="transaction-heading-actions">{action}</div>}</div>
  {filters&&<div className="transaction-filters">{filters}</div>}
  <form className="receiving-filter" onSubmit={e=>{e.preventDefault();change({q:search,page:'1'});}}><label>{searchLabel}<input ref={searchInput} value={search} maxLength={160} onChange={e=>setSearch(e.target.value)}/></label><button className="btn btn-outline-secondary">Cari</button></form>
  {!query.data?(query.error?<div role="alert" className="receiving-error">{error(query.error)}<button type="button" className="btn btn-outline-secondary" onClick={()=>void query.refetch()}>Coba lagi</button></div>:<LoadingStatus/>):<>
   {query.isError&&<div role="alert" className="receiving-error">{error(query.error)} Hasil terakhir tetap ditampilkan.<button type="button" className="btn btn-outline-secondary" onClick={()=>void(query.isFetchNextPageError?query.fetchNextPage():query.refetch())}>Coba lagi</button></div>}
   <div ref={container} className="transaction-list">{!items.length?<div className="receiving-empty">{empty}</div>:mobile?<ul>{items.map((r,index)=>{const month=r.date.slice(0,7),previous=items[index-1]?.date.slice(0,7);return <Fragment key={r.id}>{monthly&&month!==previous&&<li className="transaction-month"><h3>{new Intl.DateTimeFormat('id-ID',{month:'long',year:'numeric',timeZone:'UTC'}).format(new Date(r.date+'T00:00:00Z'))}</h3></li>}<li data-transaction-id={r.id}>{link(r,<><div><strong>{r.name}</strong><span>{r.number}</span></div><strong className="transaction-amount">{r.amountText??rupiah(r.amount)}</strong><div>{r.date&&<time>{date(r.date)}</time>}<span className="receiving-badge">{r.status}</span></div>{r.hint&&<small>{r.hint}</small>}</>)}{source(r)}</li></Fragment>;})}</ul>:<div className="table-wrap" role="region" tabIndex={0} aria-label={title}><table><caption className={titleRole==='page'?'transaction-page-title':undefined}>{title}</caption>{columns?<><thead><tr>{columns.map(c=><th key={c.label} className={c.amount?'transaction-amount':undefined}>{c.label}</th>)}</tr></thead><tbody>{items.map(r=>{const value=sources.get(r.id)!;return <tr key={r.id} data-transaction-id={r.id}>{columns.map((c,index)=><td key={c.label} className={c.amount?'transaction-amount':undefined}>{index?c.cell(value):link(r,c.cell(value))}</td>)}</tr>;})}</tbody></>:<><thead><tr><th>{partyLabel}</th><th>Tanggal</th><th>Status</th><th>Jumlah</th></tr></thead><tbody>{items.map(r=><tr key={r.id} data-transaction-id={r.id}><td>{link(r,<><strong>{r.name}</strong><span>{r.number}</span>{r.hint&&<small>{r.hint}</small>}</>)}{source(r)}</td><td>{date(r.date)}</td><td>{r.status}{!r.to&&!r.href&&r.disabledReason&&<small>{r.disabledReason}</small>}</td><td className="transaction-amount">{r.amountText??rupiah(r.amount)}</td></tr>)}</tbody></>}</table></div>}</div>
   <div ref={sentinel} aria-hidden="true"/>
   <div className="receiving-pagination"><label>Tampilkan<select aria-label="Jumlah per halaman" value={size} onChange={e=>change({per_page:e.target.value,page:'1'})}>{[10,20,50,100].map(n=><option key={n}>{n}</option>)}</select></label>{last?.total!=null&&<span>{last.total} {unit}</span>}
    {mobile?<button type="button" className="btn btn-outline-secondary" disabled={!query.hasNextPage||query.isFetching} onClick={()=>void more()}>{query.isFetchingNextPage?'Memuat…':query.hasNextPage?'Muat berikutnya':'Semua sudah ditampilkan'}</button>:<><button type="button" className="btn btn-outline-secondary" disabled={page<=1||query.isFetching} onClick={()=>change({page:String(page-1)})}>Sebelumnya</button><span>Halaman {page}</span><button type="button" className="btn btn-outline-secondary" disabled={!last?.more||query.isFetching} onClick={()=>change({page:String(page+1)})}>Berikutnya</button></>}
   </div>
  </>}
 </section>;
}
