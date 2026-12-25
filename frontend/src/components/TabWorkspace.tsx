import {useLayoutEffect,useRef,useState,type ReactNode} from 'react';
import {useQuery} from '@tanstack/react-query';
import {useLocation,useNavigate,useSearchParams} from 'react-router-dom';
import {LoadingStatus} from './LoadingStatus';
import {accessChanged,scope,type Session} from '../receiving/api';

export type TabPage={title:string;trail?:readonly (readonly [label:string,href:string])[]};
const clean=(pathname:string)=>pathname.replace(/\/$/,'');

export const labelOf=<K extends string>(labels:Record<K,string>,value:string|null):K|'semua'=>value&&Object.hasOwn(labels,value)?value as K:'semua';
export function useFilter(){
 const[params,setParams]=useSearchParams();
 const set=(name:string,value:string)=>{const next=new URLSearchParams(params);if(value)next.set(name,value);else next.delete(name);next.delete('page');setParams(next);};
 return{params,setParams,set};
}
export function Select({label,value,options,empty,onChange}:{label:string;value:string;options:readonly (readonly [string,string])[];empty?:string;onChange:(value:string)=>void}){
 return <label>{label}<select value={value} onChange={e=>onChange(e.target.value)}>{empty&&<option value="">{empty}</option>}{options.map(([key,text])=><option key={key} value={key}>{text}</option>)}</select></label>;
}

/** The server draws the heading and tabs once; a tab only changes what they say. */
function useShell(path:string,pages:Record<string,TabPage>,nav:string){
 const navigate=useNavigate();const first=useRef(path);
 useLayoutEffect(()=>{
  const page=pages[path];if(!page)return;
  for(const link of document.querySelectorAll<HTMLAnchorElement>(nav+' a')){
   // A parent tab lists every page it stands for.
   if(link.dataset.tabCurrent?.split(' ').includes(path)??clean(link.pathname)===path)link.setAttribute('aria-current','page');else link.removeAttribute('aria-current');}
  for(const part of document.querySelectorAll<HTMLElement>('[data-tab-paths]'))part.hidden=!part.dataset.tabPaths!.split(' ').includes(path);
  if(first.current===path)return;
  first.current='';document.querySelector('[data-tab-notice]')?.remove();
  document.title=page.title+' · Lajur';
  const heading=document.querySelector('.page-route-label');if(heading)heading.textContent=page.title;
  document.querySelector<HTMLElement>('.page-location')?.setAttribute('data-navigation-path',path);
  const leaf=document.createElement('li'),label=document.createElement('span');label.setAttribute('aria-current','page');label.textContent=page.title;leaf.append(label);
  const parents=(page.trail??[]).map(([text,href])=>{const item=document.createElement('li'),link=document.createElement('a');link.href=href;link.textContent=text;item.append(link);return item;});
  document.getElementById('page-breadcrumb')?.replaceChildren(...parents,leaf);
 },[path]);
 useLayoutEffect(()=>{
  const click=(event:MouseEvent)=>{
   if(event.defaultPrevented||event.button||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey||!(event.target instanceof Element))return;
   const link=event.target.closest<HTMLAnchorElement>(nav+' a');
   if(!link||link.target||link.origin!==location.origin||!Object.hasOwn(pages,clean(link.pathname)))return;
   event.preventDefault();if(link.href!==location.href)void navigate(link.pathname+link.search);
  };
  const roots=[...document.querySelectorAll<HTMLElement>(nav)];
  for(const root of roots)root.addEventListener('click',click);
  return()=>{for(const root of roots)root.removeEventListener('click',click);};
 },[navigate]);
}
type Props={name:string;pages:Record<string,TabPage>;nav:string;bootstrap:(signal:AbortSignal)=>Promise<Session>;children:(path:string,session:Session,onLost:()=>void)=>ReactNode};
/** Sibling lists under server-drawn tabs: one session check, then only the open list is read. */
export function TabWorkspace({name,pages,nav,bootstrap,children}:Props){
 const path=clean(useLocation().pathname);const[lost,setLost]=useState(false);
 const check=useQuery({queryKey:[name+'-bootstrap'],queryFn:({signal})=>bootstrap(signal)});
 const first=useRef<Session|null>(null);if(check.data&&!first.current)first.current=check.data;
 const session=first.current;
 const changed=lost||accessChanged(check.error)||!!session&&!!check.data&&scope(check.data).join()!==scope(session).join();
 useShell(path,pages,nav);
 return <div className="receiving-app">{changed?<div role="alert" className="receiving-error">Sesi atau perusahaan berubah. Muat ulang halaman untuk melanjutkan.<button type="button" className="btn btn-outline-secondary" onClick={()=>window.location.reload()}>Muat ulang</button></div>:session?children(path,session,()=>setLost(true)):check.error?<div role="alert" className="receiving-error">{check.error.message}<button type="button" className="btn btn-outline-secondary" onClick={()=>void check.refetch()}>Coba lagi</button></div>:<LoadingStatus/>}</div>;
}
