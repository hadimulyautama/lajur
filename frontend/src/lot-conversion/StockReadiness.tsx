import { date } from './api';
import { quantityLabel, remaining, type MaterialAvailability } from './availability';
import './stock-readiness.scss';
export function StockReadiness({ day, material, used, repeated, pending, error, retry, selected }: {
  day: string; material?: MaterialAvailability; used: string | null; repeated: boolean;
  pending: boolean; error?: string; retry: () => void; selected: boolean;
}) {
  const ready = material?.state === 'ready' && !pending && !error && selected;
  const left = ready ? remaining(material.available_quantity_base!, used) : null;
  const amount = (v: string | null) => v === null ? '—' : quantityLabel(v) + ' ' + material?.base_unit;
  const exceeded = left?.startsWith('−');
  return <div className="conversion-stock-readiness" aria-busy={pending}>
    <dl><div><dt>Stok siap{selected && ' · ' + date(day)}</dt><dd>{ready ? amount(material.available_quantity_base) : '—'}</dd></div>
      <div><dt>Dipakai{repeated && ' · semua baris'}</dt><dd>{material ? amount(used) : '—'}</dd></div>
      <div><dt>Sisa</dt><dd className={exceeded ? 'field-error' : undefined}>{amount(left)}</dd></div></dl>
    {pending ? <span className="stock-check" role="status"><span aria-hidden="true">◌</span><span className="visually-hidden">Memeriksa stok pada tanggal dan gudang terpilih.</span></span>
      : !selected ? <p>Pilih gudang, formula dan tanggal untuk memeriksa stok.</p>
      : error ? <p role="alert">{error} <button type="button" className="btn btn-link" onClick={retry}>Coba lagi</button></p>
      : material?.state === 'blocked' ? <p role="status">{material.reason}</p>
      : ready && used === null ? <p>Lengkapi jumlah bahan yang sah untuk menghitung pemakaian dan sisa.</p>
      : exceeded ? <p role="status">Pemakaian seluruh baris barang ini melebihi stok siap. Sesuaikan jumlah atau periksa stok terbaru.</p>
      : null}
    {ready && <p>{repeated ? 'Pemakaian dijumlahkan dari seluruh baris barang yang sama. ' : ''}Saldo belum dicadangkan. Pilihan lot dan seluruh isian diperiksa lagi sebelum Simpan.</p>}
  </div>;
}
