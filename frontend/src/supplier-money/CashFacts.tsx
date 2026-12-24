import type {Schema} from './api';
/** Display the server's cash source; an allocation never creates a cash leg. */
export function SupplierMoneyCashFacts({kind,cash}:{kind:string;cash:Schema['Choice']|null|undefined}){
 if(kind==='direct_goods_allocation')return <div><dt>Perpindahan kas</dt><dd>Tidak ada. Alokasi memakai DP yang sudah dibayar.</dd></div>;
 return <div><dt>Rekening {kind==='advance_refund'?'penerimaan':'pembayaran'}</dt><dd>{cash?<>{cash.label} · {cash.value}</>:<span role="status">Rekening sumber belum tersedia.</span>}</dd></div>;
}
