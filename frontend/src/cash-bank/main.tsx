import {createRoot} from 'react-dom/client';
import {CashBankRoot} from './App';
const node=document.getElementById('lajur-cash-bank');
if(node)createRoot(node).render(<CashBankRoot ledger={node.dataset.ledger==='1'}/>);
