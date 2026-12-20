import {createRoot} from 'react-dom/client';
import {PurchaseEntry} from './PurchaseEntry';
const target=document.getElementById('lajur-purchase-entry');
const source=document.getElementById('lajur-purchase-entry-config');
if(target){
 let config:unknown=null;
 if(source instanceof HTMLScriptElement&&source.type==='application/json'){
  try{config=JSON.parse(source.textContent??'');}catch{/* The component shows a fail-closed state; no grants are inferred. */}
 }
 createRoot(target).render(<PurchaseEntry config={config}/>);
}
