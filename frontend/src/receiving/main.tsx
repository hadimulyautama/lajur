// Entry is independently buildable; no posting UI is enabled before its API contract and writer pass QA.
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
const node=document.getElementById('lajur-receiving');
if(node)createRoot(node).render(<BrowserRouter><main><h1>Penerimaan Barang</h1><p>Modul belum diaktifkan. Tidak ada transaksi disimpan.</p></main></BrowserRouter>);
