import {createRoot} from 'react-dom/client';
import {AssetRegisterRoot} from './App';
const node=document.getElementById('lajur-asset-register');
if(node)createRoot(node).render(<AssetRegisterRoot/>);
