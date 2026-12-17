import {createRoot} from 'react-dom/client';
import {SettingsEmpty} from '../components/SettingsEmpty';
const node=document.getElementById('settings-empty');
if(node)createRoot(node).render(<SettingsEmpty/>);
