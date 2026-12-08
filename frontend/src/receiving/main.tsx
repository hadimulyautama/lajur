import {createRoot} from 'react-dom/client';
import {ReceivingRoot} from './App';
const node=document.getElementById('lajur-receiving');
if(node)createRoot(node).render(<ReceivingRoot/>);
