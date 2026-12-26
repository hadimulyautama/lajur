import {createRoot} from 'react-dom/client';
import {SalesDocumentsRoot} from './App';
const node=document.getElementById('lajur-sales-documents');
if(node)createRoot(node).render(<SalesDocumentsRoot/>);
