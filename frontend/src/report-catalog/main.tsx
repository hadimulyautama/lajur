import {createRoot} from 'react-dom/client';
import {ReportCatalog,type CatalogConfig,type ReportLink} from './App';
const paths=new Set(['/laporan/neraca','/laporan/arus-kas','/laporan/laba-rugi','/laporan/neraca-saldo','/buku-besar','/jurnal-umum','/kas-bank','/penjualan/piutang','/pembelian/utang','/pembelian/penyelesaian/retur','/pembelian/penyelesaian/refund','/biaya/dokumen/laporan','/biaya-terutang/laporan','/persediaan/kartu-stok']);
export function parseConfig(raw:string):CatalogConfig{
 const x=JSON.parse(raw)as CatalogConfig;if(!x||typeof x.actor!=='string'||typeof x.company!=='string'||!Array.isArray(x.reports)||x.reports.length>32)throw Error('Invalid catalog');
 const seen=new Set<string>();const reports=x.reports.filter((r:ReportLink)=>{if(!r||typeof r.id!=='string'||!/^[a-z-]{1,40}$/.test(r.id)||seen.has(r.id)||![r.title,r.category,r.description,r.href].every(v=>typeof v==='string'))return false;const url=new URL(r.href,location.origin);if(!r.href.startsWith('/')||url.origin!==location.origin||!paths.has(url.pathname)||url.username||url.password||r.href.startsWith('//')||/[\\\x00-\x1f]/.test(r.href))return false;seen.add(r.id);return true;});return{actor:x.actor,company:x.company,reports};
}
const host=document.getElementById('report-catalog'),config=document.getElementById('report-catalog-config');
if(host&&config){try{const value=parseConfig(config.textContent??'');createRoot(host).render(<ReportCatalog {...value}/>);}catch{const message=document.createElement('p');message.setAttribute('role','alert');message.textContent='Pencarian laporan belum dapat dimuat. Tautan laporan di bawah tetap dapat digunakan.';host.prepend(message);}}
