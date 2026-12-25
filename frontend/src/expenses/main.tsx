import {createRoot} from 'react-dom/client';
import {ExpensesRoot} from './App';
const node=document.getElementById('lajur-expenses');
if(node)createRoot(node).render(<ExpensesRoot/>);
