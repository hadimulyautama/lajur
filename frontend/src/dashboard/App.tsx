import {PageTitle} from '../components/PageTitle';
import {useEffect,useState} from 'react';
import {rupiah} from '../components/money';
import {readCash,type Config,type CashSummary} from './model';
import './dashboard.css';

type State = {kind:'loading'} | {kind:'unavailable';message:string} | {kind:'ready';cash:CashSummary};
const date = (s:string) => new Intl.DateTimeFormat('id-ID',{day:'numeric',month:'long',year:'numeric',timeZone:'Asia/Jakarta'}).format(new Date(s+'T00:00:00Z'));
const readTime = (s:string) => new Intl.DateTimeFormat('id-ID',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit',timeZone:'Asia/Jakarta'}).format(new Date(s));
function Link({href,children}:{href:string|undefined;children:React.ReactNode}) {return href ? <a className="dashboard-link" href={href}>{children}<span aria-hidden="true"> ↗</span></a> : null;}
function Missing({text}:{text?:string}) {return <><strong className="dashboard-missing">Belum tersedia</strong>{text&&<p className="dashboard-note">{text}</p>}</>;}

export function Dashboard({config}:{config:Config}) {
 return <Workspace key={config.actor+'/'+config.company+'/'+config.cashAvailable} config={config}/>;
}
function Workspace({config}:{config:Config}) {
 const [epoch,setEpoch] = useState(0);
 const [state,setState] = useState<State>({kind:'loading'});
 useEffect(()=>{
  const controller = new AbortController();
  if (!config.cashAvailable) {setState({kind:'unavailable',message:'Ringkasan saldo belum tersedia untuk akses atau fitur saat ini.'});return ()=>controller.abort();}
  setState({kind:'loading'});
  void readCash(config,controller.signal).then(cash=>{if(!controller.signal.aborted)setState({kind:'ready',cash});},()=>{if(!controller.signal.aborted)setState({kind:'unavailable',message:'Saldo belum dapat dimuat atau diverifikasi. Coba lagi, atau buka Kas & Bank bila tersedia.'});});
  return ()=>controller.abort();
 },[config.company,config.actor,config.cashAvailable,epoch]);
 const cash=state.kind==='ready'?state.cash:null;
 return <article className="lajur-dashboard" aria-labelledby="dashboard-title">
  <header className="dashboard-heading"><div><p className="dashboard-eyebrow">RINGKASAN PERUSAHAAN</p><PageTitle id="dashboard-title">Beranda</PageTitle><p>Posisi kas dan hal yang perlu diperhatikan.</p></div><button type="button" className="dashboard-refresh" onClick={()=>{setState({kind:'loading'});setEpoch(e=>e+1);}} disabled={state.kind==='loading'||!config.cashAvailable}>Muat ulang saldo</button></header>
  <section className="dashboard-cash" aria-labelledby="dashboard-cash-title" aria-busy={state.kind==='loading'}>
   <div className="dashboard-cash-top"><div><p className="dashboard-eyebrow">KAS & BANK</p><h2 id="dashboard-cash-title">Saldo menurut pembukuan</h2></div><span className="dashboard-book-label">Buku perusahaan</span></div>
   <div className="dashboard-balance" aria-live="polite">{state.kind==='loading'?<span className="dashboard-sr-only" role="status">Saldo sedang dibaca.</span>:cash?rupiah(cash.closing):<span>Belum tersedia</span>}</div>
   {cash?<p className="dashboard-cutoff">Tanggal buku {date(cash.cutoff)} · Dibaca {readTime(cash.readAt)} WIB</p>:state.kind==='unavailable'?<p className="dashboard-cutoff">{state.message}</p>:null}
   <div className="dashboard-cash-footer"><span>Saldo buku · bukan saldo bank real-time</span><Link href={config.links.cash}>Lihat Kas & Bank</Link></div>
  </section>
  <div className="dashboard-period"><span>AKTIVITAS BULAN INI</span><p>{cash?date(cash.from)+' – '+date(cash.cutoff):'Tanggal buku belum tersedia'}</p></div>
  <section className="dashboard-invoices" aria-label="Ringkasan faktur">
   <section className="dashboard-invoice"><p className="dashboard-eyebrow">PENJUALAN</p><h2>Total faktur penjualan</h2><Missing text="Total faktur lengkap untuk periode ini belum terhubung."/><Link href={config.links.sales}>Buka Penjualan</Link></section>
   <section className="dashboard-invoice"><p className="dashboard-eyebrow">PEMBELIAN</p><h2>Total faktur pembelian</h2><Missing text="Total faktur lengkap untuk periode ini belum terhubung."/><Link href={config.links.purchases}>Buka Pembelian</Link></section>
  </section>
  <section className="dashboard-priorities" aria-labelledby="dashboard-priority-title"><div className="dashboard-section-head"><div><p className="dashboard-eyebrow">TINDAK LANJUT</p><h2 id="dashboard-priority-title">Perlu didahulukan</h2></div><span>Jatuh tempo terpisah dari periode aktivitas</span></div>
   <div className="dashboard-priority"><span className="dashboard-marker" aria-hidden="true">!</span><div><h3>Piutang lewat jatuh tempo</h3><p>Ringkasan nominal dan jumlah tagihan belum tersedia.</p><Link href={config.links.receivables}>Tinjau piutang</Link></div><Missing/></div>
   <div className="dashboard-priority"><span className="dashboard-marker" aria-hidden="true">↗</span><div><h3>Utang jatuh tempo dalam 7 hari</h3><p>Ringkasan berdasarkan tanggal jatuh tempo belum tersedia.</p><Link href={config.links.payables}>Tinjau utang</Link></div><Missing/></div>
   <div className="dashboard-priority"><span className="dashboard-marker" aria-hidden="true">✓</span><div><h3>Draf jurnal belum diposting</h3><p>Jumlah draf untuk ditinjau belum tersedia.</p><Link href={config.links.drafts}>Buka draf jurnal</Link></div><Missing/></div>
  </section>
  <section className="dashboard-movement" aria-labelledby="dashboard-movement-title"><p className="dashboard-eyebrow">PERGERAKAN BUKU</p><h2 id="dashboard-movement-title">Perubahan kas bulan ini</h2><p className="dashboard-note">Dari saldo awal sampai tanggal buku yang ditampilkan.</p>
   <dl><div><dt>Saldo awal periode</dt><dd>{cash?rupiah(cash.opening):state.kind==='loading'?null:'Belum tersedia'}</dd></div><div><dt>Perubahan kas bersih</dt><dd>{cash?rupiah(cash.change):state.kind==='loading'?null:'Belum tersedia'}</dd></div><div><dt>Saldo akhir periode</dt><dd>{cash?rupiah(cash.closing):state.kind==='loading'?null:'Belum tersedia'}</dd></div></dl>
  </section>
 </article>;
}
