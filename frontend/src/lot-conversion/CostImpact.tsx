import { useId } from 'react';
import { rupiah } from '../components/money';
import './lot-conversion.scss';

export type CostImpactData = {
  book_method: 'FIFO' | 'AVERAGE'; book_total_minor: string;
  operational_total_minor: string | null; difference_minor: string | null;
  outputs: { id: string; label: string; quantity_base: string; base_unit: string; book_total_minor: string | null; operational_total_minor: string | null }[];
  journal_rows?: { id: string; account: string; debit_minor: string; credit_minor: string }[];
};

/** Display a server preview; this component never derives posting values. */
export function CostImpact({ data, pending = false }: { data: CostImpactData | null; pending?: boolean }) {
  const id = 'cost-impact-' + useId();
  return <section className="lot-conversion lot-cost-impact receiving-section receiving-impact" aria-labelledby={id} aria-busy={pending}>
    <h3 id={id}>Dampak biaya</h3>
    {pending && <p role="status">Menghitung dampak dari server…</p>}
    {!data ? !pending && <p className="lot-empty">Lengkapi bahan dan hasil untuk melihat dampak biaya.</p> : <>
      {pending && <p className="lot-help">Pratinjau sebelumnya ditampilkan sementara; tunggu hasil terbaru sebelum Simpan.</p>}
      <dl className="lot-cost-summary"><div><dt>Nilai pembukuan</dt><dd>{rupiah(data.book_total_minor)}</dd><small>Metode {data.book_method === 'AVERAGE' ? 'rata-rata' : 'FIFO'}</small></div><div><dt>Biaya batch produksi</dt><dd>{rupiah(data.operational_total_minor)}</dd><small>{data.operational_total_minor === null ? 'Dasar biaya operasional belum lengkap.' : 'Dasar biaya operasional batch.'}</small></div><div><dt>Selisih kedua dasar</dt><dd>{rupiah(data.difference_minor)}</dd><small>Perbandingan saja; tidak membentuk jurnal selisih.</small></div></dl>
      {data.outputs.length > 0 && <ul className="lot-output-costs" aria-label="Biaya per hasil">{data.outputs.map(output => <li key={output.id}><div className="lot-output-heading"><strong>{output.label}</strong><span>{output.quantity_base} {output.base_unit}</span></div><dl><div><dt>Nilai pembukuan</dt><dd>{rupiah(output.book_total_minor)}</dd></div><div><dt>Biaya batch produksi</dt><dd>{rupiah(output.operational_total_minor)}</dd></div></dl></li>)}</ul>}
      {data.journal_rows && data.journal_rows.length > 0 && <div className="lot-journal-wrap" tabIndex={0} role="region" aria-label="Rencana jurnal"><table><caption>Rencana jurnal dari server</caption><thead><tr><th scope="col">Akun</th><th scope="col">Debit</th><th scope="col">Kredit</th></tr></thead><tbody>{data.journal_rows.map(row => <tr key={row.id}><th scope="row">{row.account}</th><td>{rupiah(row.debit_minor)}</td><td>{rupiah(row.credit_minor)}</td></tr>)}</tbody></table></div>}
    </>}
  </section>;
}
