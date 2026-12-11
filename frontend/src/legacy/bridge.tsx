import { useCallback,useEffect,useState } from 'react';
import { createRoot,type Root } from 'react-dom/client';
import { flushSync } from 'react-dom';
import { QueryClient,QueryClientProvider } from '@tanstack/react-query';
import { SearchSelect,type Choice,type ChoiceReason } from '../components/SearchSelect';
import { asChoice,pageFromPort,type LegacyPort,type PortElement,type RawChoice } from './ports';
const client=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0}}});
const mounts=new Map<PortElement,{root:Root;restore:()=>void}>();
const selector='[data-picker],[data-commercial-picker],[data-asset-lookup],[data-quote-picker],[data-mfg-picker]';
function labelOf(select:HTMLSelectElement){const label=select.labels?.[0];return label ? [...label.childNodes].filter(x=>x.nodeType===Node.TEXT_NODE).map(x=>x.textContent??'').join(' ').trim().replace(/\s+/g,' ')||select.name : select.name;}
function Current({box,select,port,label,id}:{box:PortElement;select:HTMLSelectElement;port:LegacyPort;label:string;id:string}){
 const selected=port.selected();const[value,setValue]=useState<Choice|null>(selected?asChoice(selected):null);
 const [disabled,setDisabled]=useState(select.matches(':disabled')||!!select.closest('[hidden]'));const [required,setRequired]=useState(select.required);
 const main=document.querySelector<HTMLElement>('main[data-company]');const form=select.form;
 const scopeNow=()=>[main?.dataset.actor??'',main?.dataset.company??'',form?.getAttribute('action')??location.pathname,id,box.dataset.kind??box.dataset.mfgKind??'',port.context?.()??''].join('|');
 const[scope,setScope]=useState(scopeNow);
 const change=useCallback((next:Choice|null,reason:ChoiceReason)=>{setValue(next);const raw=next?.data as RawChoice|undefined;port.commit(next ? raw??{value:next.value,label:next.label}:null);select.dispatchEvent(new CustomEvent('change',{bubbles:true,detail:{lajurChoiceReason:reason}}));},[port,select]);
 const load=useCallback((q:string,page:number,signal:AbortSignal)=>pageFromPort(port,q,page,signal),[port]);
 useEffect(()=>{const refresh=()=>{const item=port.selected();setValue(item?asChoice(item):null);setDisabled(select.matches(':disabled')||!!select.closest('[hidden]'));setRequired(select.required);setScope(scopeNow());};const sync=()=>{const item=port.selected();setValue(item?asChoice(item):null);refresh();};select.addEventListener('change',sync);form?.addEventListener('change',refresh);const observer=new MutationObserver(refresh);if(form)observer.observe(form,{attributes:true,subtree:true,attributeFilter:['disabled','required','hidden']});else observer.observe(select,{attributes:true,attributeFilter:['disabled','required']});if(main)observer.observe(main,{attributes:true,attributeFilter:['data-company','data-actor']});return()=>{select.removeEventListener('change',sync);form?.removeEventListener('change',refresh);observer.disconnect();};},[select,form,main,port]);
 return <QueryClientProvider client={client}><SearchSelect hint={box.dataset.lajurChoiceHint} label={label} id={id} value={value} onChange={change} load={load} scope={scope} disabled={disabled} required={required}/></QueryClientProvider>;
}
function restoreNotes(box:HTMLElement){
 for(const note of box.querySelectorAll<HTMLElement>(':scope > [data-lajur-retained-note]')){
  const index=note.dataset.lajurRetainedNote;
  box.querySelector('[data-lajur-retained-note-anchor="'+index+'"]')?.replaceWith(note);delete note.dataset.lajurRetainedNote;
 }
}
function removeClonedEnhancement(box:HTMLElement){
 restoreNotes(box);
 for(const root of box.querySelectorAll(':scope > [data-lajur-choice-root]'))root.remove();
 const select=box.querySelector<HTMLSelectElement>(':scope > select.lajur-native-choice');const anchor=box.querySelector('[data-lajur-native-anchor]');if(select&&anchor){anchor.replaceWith(select);select.classList.remove('lajur-native-choice');select.removeAttribute('aria-hidden');select.removeAttribute('tabindex');}
 const pane=box.querySelector<HTMLElement>(':scope > [data-lajur-native-pane]');if(pane){while(pane.firstChild)box.insertBefore(pane.firstChild,pane);pane.remove();}
}
function mount(box:PortElement){
 if(mounts.has(box)||!box.isConnected||!box.lajurChoicePort)return;
 const hadFocus=box.contains(document.activeElement)&&document.activeElement?.tagName==='SELECT';
 removeClonedEnhancement(box);const select=box.querySelector<HTMLSelectElement>('select');if(!select||select.matches(':disabled')||select.form?.dataset.uncertain==='1')return;
 const port=box.lajurChoicePort;const label=labelOf(select);const id='lajur-choice-'+crypto.randomUUID();const anchor=document.createElement('span');anchor.dataset.lajurNativeAnchor='';select.before(anchor);
 const pane=document.createElement('div');pane.dataset.lajurNativePane='';while(box.firstChild)pane.append(box.firstChild);box.append(pane);box.prepend(select);
 const oldTab=select.getAttribute('tabindex'),oldAria=select.getAttribute('aria-hidden');select.classList.add('lajur-native-choice');select.tabIndex=-1;select.setAttribute('aria-hidden','true');
 const host=document.createElement('div');host.dataset.lajurChoiceRoot='';box.append(host);const root=createRoot(host);
 for(const[n,note]of [...pane.querySelectorAll<HTMLElement>('[data-picked-note],[data-mfg-selected-name]')].entries()){
  const marker=document.createElement('span');marker.dataset.lajurRetainedNoteAnchor=String(n);note.before(marker);note.dataset.lajurRetainedNote=String(n);box.append(note);
 }
 const focus=()=>host.querySelector<HTMLInputElement>('[role=combobox]')?.focus();const invalid=(e:Event)=>{e.preventDefault();const field=host.querySelector<HTMLInputElement>('[role=combobox]');field?.focus();field?.reportValidity();};select.addEventListener('focus',focus);select.addEventListener('invalid',invalid);
 const restore=()=>{select.removeEventListener('focus',focus);select.removeEventListener('invalid',invalid);root.unmount();host.remove();restoreNotes(box);anchor.replaceWith(select);select.classList.remove('lajur-native-choice');if(oldTab===null)select.removeAttribute('tabindex');else select.setAttribute('tabindex',oldTab);if(oldAria===null)select.removeAttribute('aria-hidden');else select.setAttribute('aria-hidden',oldAria);while(pane.firstChild)box.insertBefore(pane.firstChild,pane);pane.remove();mounts.delete(box);};
 try{flushSync(()=>root.render(<Current box={box} select={select} port={port} label={label} id={id}/>));pane.hidden=true;mounts.set(box,{root,restore});if(hadFocus)focus();}catch(error){restore();throw error;}
}
export function initializeLegacyChoices(){
 const scan=()=>{for(const[box,m]of mounts)if(!box.isConnected)m.restore();for(const box of document.querySelectorAll<PortElement>(selector))mount(box);};
 const observer=new MutationObserver(scan);
 const resume=()=>{scan();observer.observe(document.body,{childList:true,subtree:true,attributes:true,attributeFilter:['data-lajur-choice-ready','disabled']});};
 const pause=()=>{observer.disconnect();void client.cancelQueries();};
 const shown=(event:PageTransitionEvent)=>{if(event.persisted){resume();void client.invalidateQueries({queryKey:['lajur-choice']});}};
 const dispose=()=>{removeEventListener('pagehide',pause);removeEventListener('pageshow',shown);pause();for(const[,m]of [...mounts])m.restore();client.clear();};
 resume();addEventListener('pagehide',pause);addEventListener('pageshow',shown);return dispose;
}
