import {useEffect,useRef} from 'react';
import {useBlocker} from 'react-router-dom';
/** Navigation has no save side effect. Native links/unload use the browser's
 * own prompt; SPA links use one blocker. A known ACK or confirmed Batal may leave. */
export function useDocumentGuard(dirty:boolean,busy:boolean,uncertain:boolean){
 const leaving=useRef(false);
 const blocker=useBlocker(({currentLocation,nextLocation})=>!leaving.current&&(dirty||busy||uncertain)&&currentLocation.key!==nextLocation.key);
 useEffect(()=>{if(blocker.state!=='blocked')return;if(busy||uncertain){blocker.reset();return;}if(confirm('Tinggalkan isian yang belum disimpan?')){leaving.current=true;blocker.proceed();}else blocker.reset();},[blocker,busy,uncertain]);
 useEffect(()=>{const before=(e:BeforeUnloadEvent)=>{if(!leaving.current&&(dirty||busy||uncertain)){e.preventDefault();e.returnValue='';}};window.addEventListener('beforeunload',before);return()=>window.removeEventListener('beforeunload',before);},[dirty,busy,uncertain]);
 return {release:()=>{leaving.current=true;},cancel:()=>{if(busy||uncertain)return false;if(!dirty||confirm('Batalkan isian yang belum disimpan?')){leaving.current=true;return true;}return false;}};
}
