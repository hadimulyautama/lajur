/** Presentation only: existing /laporan and its tenant-scoped return position. */
export function catalogReturn(actor?:string,company?:string):string{
 if(!actor||!company)return '/laporan';
 try{
  const saved=JSON.parse(sessionStorage.getItem('lajur.report-catalog.v1:'+actor+':'+company)||'null');
  if(!saved||typeof saved.at!=='number'||!Number.isFinite(saved.at)||saved.at>Date.now()+5000||Date.now()-saved.at>=30*60*1000||typeof saved.url!=='string')return '/laporan';
  const url=new URL(saved.url,location.origin),allowed=['q','kategori','company'];
  if(url.origin!==location.origin||url.username||url.password||url.pathname!=='/laporan'||url.hash)return '/laporan';
  for(const key of url.searchParams.keys())if(!allowed.includes(key)||url.searchParams.getAll(key).length!==1)return '/laporan';
  const q=url.searchParams.get('q')||'',category=url.searchParams.get('kategori')||'Semua';
  if(q.length>160||/[\x00-\x1f\x7f-\x9f]/.test(q)||!['Semua','Keuangan','Akuntansi','Kas & Bank','Penjualan','Pembelian','Biaya','Persediaan'].includes(category))return '/laporan';
  if(url.searchParams.has('company')&&url.searchParams.get('company')!==company)return '/laporan';
  return url.pathname+url.search;
 }catch{return '/laporan';}
}

export function ReportLocation({label,actor,company}:{label:string;actor?:string;company?:string}){
 return <div className="page-location report-location"><nav aria-label="Breadcrumb"><ol id="page-breadcrumb"><li><span>Laporan</span></li><li><span aria-current="page">{label}</span></li></ol></nav><h1 className="report-route-label">{label}</h1><a className="page-back" href={catalogReturn(actor,company)} aria-label="Kembali ke Laporan"><span aria-hidden="true">←</span> Kembali</a></div>;
}
