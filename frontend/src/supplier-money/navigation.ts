/** Same-origin source return only. No arbitrary redirect or browser history guess. */
const id='[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}';
const internal=new RegExp('^/(?:tagihan|dokumen/'+id+'|dp/dokumen/'+id+'|uangsupplier(?:/dokumen/'+id+')?)$');
const native=new RegExp('^/(?:pembelian/tagihan|pembelian-aset/dokumen|pembelian/dokumen|pembelian-aset)/'+id+'$|^/kas-bank/pembayaran-pemasok$');
const receipt=new RegExp('^/pembelian/penyelesaian/(?:tagihan|(?:dp/)?dokumen/'+id+')$');
export type ReturnTarget={path:string;outsideWorkspace:boolean};
export function returnTarget(raw:unknown):ReturnTarget|null {
 if(typeof raw!=='string'||raw.length>1400||!raw.startsWith('/')||raw.startsWith('//'))return null;
 try{
  const u=new URL(raw,'https://return.invalid');if(u.origin!=='https://return.invalid'||!['','#riwayat-pembayaran','#jejak-dp'].includes(u.hash))return null;
  if(!internal.test(u.pathname)&&!native.test(u.pathname)&&!receipt.test(u.pathname))return null;
  const seen=new Set<string>();
  for(const[k,v]of u.searchParams){
   if(seen.has(k))return null;seen.add(k);
   if(k==='q'){if(v.length>120||/[\x00-\x1f\x7f]/.test(v))return null;}
   else if(k==='tab'){if(!['pemesanan','penerimaan','tagihan'].includes(v))return null;}
   else if(k==='kind'){if(!['advance_refund','batch_payment'].includes(v))return null;}
   else if(['per_page','pay_per_page'].includes(k)){if(!['10','20','50','100'].includes(v))return null;}
   else if(['page','bayar_page','pay_page','history_page','event_page','unit_page','version_page'].includes(k)){if(!/^[1-9][0-9]{0,5}$/.test(v)||Number(v)>100000)return null;}
   else return null;
  }
  return {path:(receipt.test(u.pathname)?u.pathname.replace('/pembelian/penyelesaian',''):u.pathname)+u.search+u.hash,outsideWorkspace:native.test(u.pathname)};
 }catch{return null;}
}
/** Moving between an allocation, its advance and their forms keeps the page the
 * reader came from. Anything unvalidated is dropped; other paths stay as given. */
const money=new RegExp('^(?:/pembelian/penyelesaian)?/(?:dp|uangsupplier)/dokumen/'+id+'(?:/(?:ubah|hapus))?$');
export function withOrigin(path:string,raw:unknown):string {
 const target=returnTarget(raw);
 return target&&money.test(path)?path+'?'+new URLSearchParams({from:target.path}):path;
}
/** The same validated target as an address for the server shell. */
export function originHref(raw:unknown):string|null {
 const target=returnTarget(raw);
 return target&&(target.outsideWorkspace?target.path:'/pembelian/penyelesaian'+target.path);
}
export function sourceReturn(raw:unknown,fallback:unknown='/uangsupplier'):ReturnTarget {
 return returnTarget(raw)??returnTarget(fallback)??{path:'/uangsupplier',outsideWorkspace:false};
}
