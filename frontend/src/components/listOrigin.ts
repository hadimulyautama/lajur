import {useEffect,type RefObject} from 'react';
/** Server-rendered pages read this record so Kembali and Batal reopen the list
 * with the filter it was left with. They validate it again before using it. */
export function rememberListOrigin(link:HTMLAnchorElement){
 const main=document.querySelector<HTMLElement>('main[data-company]');
 if(!main?.dataset.actor||!main.dataset.company||link.origin!==location.origin||link.pathname===location.pathname)return;
 const key='lajur.navigation.v1:'+main.dataset.actor+':'+main.dataset.company,at=Date.now();
 try{
  const raw=JSON.parse(sessionStorage.getItem(key)??'null') as {links?:Record<string,unknown>}|null;
  const links=raw&&typeof raw.links==='object'&&raw.links?raw.links:{};
  links[link.pathname]={url:location.pathname+location.search,y:0,anchor:link.pathname+link.search,at};
  sessionStorage.setItem(key,JSON.stringify({...raw,links,restore:null,at}));
 }catch{/* the page then falls back to its unfiltered list */}
}
export function useListOrigin(container:RefObject<HTMLElement|null>){
 useEffect(()=>{
  const node=container.current;if(!node)return;
  const click=(e:MouseEvent)=>{
   const link=e.target instanceof Element?e.target.closest<HTMLAnchorElement>('a[href]'):null;
   if(link&&!link.target&&!e.button&&!e.metaKey&&!e.ctrlKey&&!e.shiftKey&&!e.altKey)rememberListOrigin(link);
  };
  node.addEventListener('click',click);return()=>node.removeEventListener('click',click);
 });
}
