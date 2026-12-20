import {PageTitle} from '../components/PageTitle';
import {entryModel,type EntryChoice} from './model';
import './purchase-entry.css';
function Icon({kind}:{kind:EntryChoice['icon']}){
 const path=kind==='box'?<><path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="M3 8v9l9 5 9-5V8M12 13v9M7.5 5.5l9 5"/></>:kind==='building'?<><path d="M5 21V5h14v16M3 21h18M9 9h1m4 0h1M9 13h1m4 0h1M10 21v-4h4v4"/></>:<><path d="M6 3h12v19l-3-2-3 2-3-2-3 2V3ZM9 8h6M9 12h6M9 16h3"/></>;
 return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">{path}</svg>;
}
/** Unmounted candidate: plug in existing authorized context only after host review. */
export function PurchaseEntry({config}:{config:unknown}){
 const model=entryModel(config);
 if(!model.ok)return <section className="purchase-entry"><p className="entry-alert" role="alert">Pilihan pembelian belum dapat diverifikasi. Muat ulang halaman pada perusahaan yang benar.</p></section>;
 return <section className="purchase-entry" aria-label="Kategori Pembelian">
  <PageTitle as="h2">Kategori Pembelian</PageTitle>
  <p className="entry-intro">Pilih jenis kebutuhan untuk membuka alur yang sesuai.</p>
  {model.choices.length?<nav className="entry-grid" aria-label="Pilih kategori pembelian">{model.choices.map(choice=><a className="entry-card" href={choice.href} key={choice.id} aria-describedby={'entry-note-'+choice.id}>
   <span className="entry-icon"><Icon kind={choice.icon}/></span>
   <span className="entry-content"><strong>{choice.label}</strong><span>{choice.description}</span></span>
   <span className="entry-bottom"><span id={'entry-note-'+choice.id}>{choice.note}</span><span className="entry-arrow" aria-hidden="true">↗</span></span>
  </a>)}</nav>:<p className="entry-empty" role="status">Tidak ada kategori pembelian yang tersedia untuk akses saat ini.</p>}
  {model.choices.some(x=>x.id==='expense')&&<p className="entry-footnote">Biaya / Jasa membuka alur Biaya yang sudah ada. Satu tagihan campuran Barang, Aset dan Jasa belum tersedia.</p>}
 </section>;
}
