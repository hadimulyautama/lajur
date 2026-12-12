import {useEffect,useRef,useState} from 'react';
import './catalog.scss';
export type ReportLink={id:string;title:string;category:string;description:string;href:string};
export type CatalogConfig={actor:string;company:string;reports:ReportLink[]};
const categories=['Keuangan','Akuntansi','Kas & Bank','Penjualan','Pembelian','Biaya','Persediaan'];
function readFilters(){const p=new URLSearchParams(location.search);return {q:(p.get('q')??'').slice(0,160),category:categories.includes(p.get('kategori')??'')?p.get('kategori')!:'Semua'};}
export function ReportCatalog({actor,company,reports}:CatalogConfig){
 const initial=readFilters();const[q,setQ]=useState(initial.q),[category,setCategory]=useState(initial.category);const root=useRef<HTMLDivElement>(null);
 const stateKey='lajur.report-catalog.v1:'+actor+':'+company;
 const selected=reports.filter(r=>(category==='Semua'||r.category===category)&&(r.title+' '+r.description+' '+r.category).toLocaleLowerCase('id').includes(q.trim().toLocaleLowerCase('id')));
 useEffect(()=>{const sync=()=>{const f=readFilters();setQ(f.q);setCategory(f.category);};addEventListener('popstate',sync);return()=>removeEventListener('popstate',sync);},[]);
 useEffect(()=>{try{const old=JSON.parse(sessionStorage.getItem(stateKey)||'null');if(old&&typeof old.at==='number'&&Number.isFinite(old.at)&&old.at<=Date.now()+5000&&old.url===location.pathname+location.search&&Date.now()-old.at<30*60*1000){requestAnimationFrame(()=>{const a=[...root.current?.querySelectorAll<HTMLAnchorElement>('a[data-report-id]')??[]].find(a=>a.dataset.reportId===old.id);if(a){a.focus({preventScroll:true});a.scrollIntoView({block:'center'});}else scrollTo(0,Math.max(0,Math.min(old.y||0,1000000)));});}}catch{/* navigation works with storage disabled */}},[stateKey]);
 const filter=(value:string,group:string)=>{setQ(value);setCategory(group);const p=new URLSearchParams(location.search);p.delete('q');p.delete('kategori');if(value)p.set('q',value);if(group!=='Semua')p.set('kategori',group);history.replaceState(history.state,'',location.pathname+(p.size?'?'+p:''));};
 const remember=(id:string)=>{try{sessionStorage.setItem(stateKey,JSON.stringify({id,url:location.pathname+location.search,y:scrollY,at:Date.now()}));}catch{/* Back still works */}};
 return <div className="report-catalog" ref={root} aria-label="Laporan"><h1 className="catalog-sr-only">Laporan</h1>
  <form className="catalog-filter" role="search" aria-label="Cari laporan" onSubmit={e=>e.preventDefault()}>
   <label htmlFor="report-search">Cari laporan<input id="report-search" type="search" maxLength={160} value={q} placeholder="Nama laporan" onChange={e=>filter(e.target.value,category)}/></label>
   <label htmlFor="report-category">Kategori<select id="report-category" value={category} onChange={e=>filter(q,e.target.value)}><option>Semua</option>{categories.filter(c=>reports.some(r=>r.category===c)).map(c=><option key={c}>{c}</option>)}</select></label>
   <button type="button" className="catalog-reset" onClick={()=>filter('','Semua')} disabled={!q&&category==='Semua'}>Reset</button>
  </form>
  <p className="catalog-count" role="status" aria-live="polite">{selected.length} laporan{category!=='Semua'?' · '+category:''}</p>
  {!reports.length?<section className="catalog-empty"><h2>Belum ada laporan yang tersedia</h2><p>Laporan akan muncul sesuai fitur dan akses perusahaan aktif.</p></section>:!selected.length?<section className="catalog-empty"><h2>Tidak ada laporan yang cocok</h2><p>Ubah nama atau kategori untuk melihat laporan lain.</p><button type="button" onClick={()=>filter('','Semua')}>Tampilkan semua laporan</button></section>:categories.filter(c=>selected.some(r=>r.category===c)).map((c,i)=><section className="catalog-group" key={c} aria-labelledby={'catalog-group-'+i}>
   <h2 id={'catalog-group-'+i}>{c}</h2><ul className="catalog-list">{selected.filter(r=>r.category===c).map(r=><li key={r.id}><a className="catalog-card" href={r.href} data-report-id={r.id} onClick={()=>remember(r.id)}><span className="catalog-card-name">{r.title}</span><span className="catalog-card-description">{r.description}</span><span className="catalog-arrow" aria-hidden="true">→</span></a></li>)}</ul>
  </section>)}
 </div>;
}
