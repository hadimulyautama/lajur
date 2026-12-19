import {createRoot} from 'react-dom/client';
import {Dashboard} from './App';
import {uuid} from '../components/exactRecovery';
import type {Config} from './model';
const root=document.getElementById('lajur-dashboard'),payload=document.getElementById('lajur-dashboard-config');
if(root&&payload){
 try{
  const config=JSON.parse(payload.textContent??'') as Config;
  const allowed:Record<string,string[]>= {cash:['/kas-bank'],sales:['/penjualan','/penjualan/penawaran'],purchases:['/pembelian'],receivables:['/penjualan/piutang'],payables:['/pembelian/utang'],drafts:['/draf']};
  if(!uuid(config.company)||!uuid(config.actor)||typeof config.cashAvailable!=='boolean'||!config.links||typeof config.links!=='object'||Object.entries(config.links).some(([k,v])=>!allowed[k]?.includes(v as string)))throw Error();
  createRoot(root).render(<Dashboard config={config}/>);
 }catch{root.textContent='Konteks Beranda belum dapat diperiksa. Buka kembali halaman.';}
}
