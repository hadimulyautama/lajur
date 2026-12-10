import {rupiah,type Schema} from './api';
/** All quantities and money below come from the server preview. */
export function SalesReturnImpact({value}:{value:Schema['SalesReturnPreview']}){
 return <section className="receiving-impact" aria-label="Dampak sebelum Simpan">
  <h3>Dampak sebelum Simpan</h3><p>{value.message}</p>
  <dl className="receiving-facts">
   <div><dt>Jumlah retur</dt><dd>{value.before.quantity} → <strong>{value.after.quantity} {value.unit}</strong></dd></div>
   <div><dt>Sisa pengiriman yang dapat diretur</dt><dd>{value.remaining_after} {value.unit}</dd></div>
   <div><dt>Nilai barang kembali</dt><dd>{rupiah(value.before.inventory_minor)} → <strong>{rupiah(value.after.inventory_minor)}</strong></dd></div>
   <div><dt>Pengurang penjualan belum ditagih</dt><dd>{rupiah(value.before.unbilled_minor)} → <strong>{rupiah(value.after.unbilled_minor)}</strong></dd></div>
   <div><dt>Pengurang PPN</dt><dd>{rupiah(value.before.vat_minor)} → <strong>{rupiah(value.after.vat_minor)}</strong></dd></div>
  </dl>
  <p>Retur ini tidak mencatat penerimaan atau pengeluaran kas.</p>
  <details><summary>Rincian jurnal</summary>{value.journal.map((leg,index)=><div key={index}>
   <h4>{leg.kind==='inverse'?'Pembalik catatan lama':'Pencatatan baru'}</h4>
   <div className="table-wrap"><table><thead><tr><th>Akun</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>{leg.lines.map((line,i)=><tr key={i}><td>{line.label}</td><td>{rupiah(line.debit_minor)}</td><td>{rupiah(line.credit_minor)}</td></tr>)}</tbody></table></div>
  </div>)}</details>
 </section>;
}
