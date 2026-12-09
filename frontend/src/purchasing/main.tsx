import {createRoot} from 'react-dom/client';
import {PurchasingRoot} from './App';
const node=document.getElementById('lajur-purchasing');
if(node)createRoot(node).render(<PurchasingRoot/>);
