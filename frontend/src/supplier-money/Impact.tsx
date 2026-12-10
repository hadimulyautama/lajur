import {date,rupiah,type Schema} from './api';
/** Render verified server impact. Never derive posted costs or balances here. */
export function SupplierMoneyImpact({preview}:{preview:Schema['SupplierMoneyPreview']}) {
 return <section className="receiving-impact" aria-label="Dampak sebelum Simpan">
  <h3>Dampak sebelum Simpan</h3><p>{preview.message}</p>
  <p>{preview.supplier.label} · {date(preview.date)}</p>
  <dl className="receiving-facts"><div><dt>{preview.action==='delete'?'Jumlah yang dihapus':preview.action==='update'?'Jumlah setelah koreksi':'Jumlah transaksi'}</dt><dd>{rupiah(preview.amount_minor)}</dd></div><div><dt>Perubahan kas buku (neto)</dt><dd>{rupiah(preview.cash_change_minor)}</dd></div></dl>
  {!!preview.cash_effects.length&&<ul className="receiving-history" aria-label="Dampak per rekening">{preview.cash_effects.map(v=><li key={v.account.value}><strong>{v.account.label}</strong><span>{rupiah(v.change_minor)}</span></li>)}</ul>}
  {!!preview.advance_effects.length&&<ul className="receiving-history" aria-label="Sisa DP per sumber">{preview.advance_effects.map(v=><li key={v.source.scope+':'+v.source.advance_event_id}><strong>{v.number}</strong><span>Sisa DP: {rupiah(v.before_minor)} → <strong>{rupiah(v.after_minor)}</strong></span></li>)}</ul>}
  {!!preview.invoice_effects.length&&<ul className="receiving-history" aria-label="Sisa per tagihan">{preview.invoice_effects.map(v=><li key={v.source.scope+':'+v.source.document_id}><strong>{v.number}</strong><span>Sisa tagihan: {rupiah(v.before_minor)} → <strong>{rupiah(v.after_minor)}</strong></span><span>Alokasi pembayaran ini: {rupiah(v.applied_before_minor)} → {rupiah(v.applied_after_minor)}</span></li>)}</ul>}
  <details><summary>Rincian jurnal</summary>{[{label:'Pembalik catatan lama',rows:preview.reversal_journal},{label:'Pencatatan baru',rows:preview.journal}].filter(v=>v.rows.length).map(v=><div key={v.label}><h4>{v.label}</h4><div className="table-wrap"><table><thead><tr><th>Akun</th><th>Debit</th><th>Kredit</th></tr></thead><tbody>{v.rows.map((l,i)=><tr key={l.account+':'+i}><td>{l.label}</td><td>{rupiah(l.debit_minor)}</td><td>{rupiah(l.credit_minor)}</td></tr>)}</tbody></table></div></div>)}</details>
 </section>;
}
