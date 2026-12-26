import {createRoot} from 'react-dom/client';
import {PurchasePaymentsRoot,type Source} from './App';
const node=document.getElementById('lajur-purchase-payments');
if(node){
 const {kind,id,supplier,number,writable,total,receiving}=node.dataset;
 createRoot(node).render(<PurchasePaymentsRoot source={{kind:kind as Source['kind'],id:id!,supplier:supplier!,number:number!,writable:writable==='1',total,receiving:receiving==='1'}}/>);
}
