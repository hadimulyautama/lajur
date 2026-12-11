import { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react';
import Button from 'react-bootstrap/Button';
import Form from 'react-bootstrap/Form';
import type { components } from '../api/lot-conversion-generated';
import { SearchSelect, type Choice, type LoadChoices } from '../components/SearchSelect';
import { rupiah } from '../components/money';
import { quantityFromMicros, quantityMicros } from './quantity';
import './lot-conversion.scss';

// View models only. The caller maps generated API data and sends only the
// server-defined allocation fields; display metadata is never cost authority.
export type LotContext = { actor_id: string; company_id: string; product_id: string; warehouse_id: string; date?: string };
export type LotSource = { product_id: string; warehouse_id: string; label?: string; date?: string };
export type LotOption = components['schemas']['Lot'];
export type LotDisplaySource = LotOption & { context_key: string };
export type LotAllocation = components['schemas']['LotAllocation'] & { source: LotDisplaySource };
export type LotOptionPage = { items: LotOption[]; page: number; more: boolean };
export type LotLoader = (query: string, page: number, signal: AbortSignal, context: LotContext) => Promise<LotOptionPage>;
export type AllocationValidity = { valid: boolean; errors: string[]; total_quantity_base: string | null };
/** Read-only availability already validated by the form; never a reservation. */
export type LotStockState = {
  state: 'ready' | 'blocked' | 'pending' | 'error' | 'unchecked';
  available_quantity_base: string | null;
  used_quantity_base: string | null;
  reason?: string | null;
};
export type LotAllocationEditorProps = {
  source: LotSource | null; scope: Pick<LotContext, 'actor_id' | 'company_id'>;
  requiredQuantityBase: string; baseUnit: string; value: LotAllocation[];
  load: LotLoader; onChange: (value: LotAllocation[]) => void;
  onValidityChange?: (validity: AllocationValidity) => void;
  readOnly?: boolean; id?: string; readScope?: string; stock?: LotStockState;
};

export function lotContextKey(context: LotContext): string {
  return JSON.stringify([context.actor_id, context.company_id, context.product_id, context.warehouse_id, ...(context.date ? [context.date] : [])]);
}

/** Format a calendar date without constructing a timezone-dependent instant.
 * Raw ISO dates stay untouched in selected metadata and command recovery. */
function originDate(raw: string | null, unknown = 'Belum diketahui'): string {
  if (raw === null) return unknown;
  const parts = /^(\d{4})-(\d{2})-(\d{2})$/.exec(raw);
  if (!parts) return 'Tanggal tidak sah';
  const [, year, month, day] = parts, y = Number(year), m = Number(month), d = Number(day);
  const leap = y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0);
  const days = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  if (y < 1 || m < 1 || m > 12 || d < 1 || d > days[m - 1]) return 'Tanggal tidak sah';
  return day + '-' + month + '-' + year;
}

export function allocationValidity(value: LotAllocation[], contextKey: string | null, required: string, baseUnit?: string): AllocationValidity {
  const errors: string[] = [];
  const needed = quantityMicros(required);
  if (!contextKey) errors.push('Pilih perusahaan, barang, dan gudang sumber terlebih dahulu.');
  if (needed === null) errors.push('Isi kebutuhan bahan yang sah dengan maksimal enam desimal.');
  if (needed === 0n && value.length) errors.push('Kebutuhan bahan nol. Hapus pilihan lot sebelumnya untuk melanjutkan tanpa lot.');
  let total = 0n; let allQuantitiesValid = true;
  const seen = new Set<string>();
  for (const allocation of value) {
    const name = allocation.source.label || allocation.lot_id;
    if (allocation.source.context_key !== contextKey) errors.push(`Lot ${name} berasal dari konteks sebelumnya. Hapus lalu pilih ulang untuk sumber saat ini.`);
    if (baseUnit && allocation.source.base_unit !== baseUnit) errors.push(`Satuan dasar lot ${name} tidak sesuai bahan. Pilih ulang lot.`);
    if (seen.has(allocation.lot_id)) errors.push(`Lot ${name} dipilih lebih dari sekali.`);
    seen.add(allocation.lot_id);
    if (!allocation.revision || allocation.revision !== allocation.source.revision || allocation.lot_id !== allocation.source.lot_id) errors.push(`Identitas atau versi lot ${name} tidak sesuai. Pilih ulang lot.`);
    const quantity = quantityMicros(allocation.quantity_base);
    const available = quantityMicros(allocation.source.available_quantity_base);
    if (quantity === null || quantity <= 0n) {
      errors.push(`Jumlah lot ${name} harus lebih dari nol dengan maksimal enam desimal.`);
      allQuantitiesValid = false;
    } else {
      total += quantity;
      if (available === null || quantity > available) errors.push(`Jumlah lot ${name} melebihi saldo yang ditampilkan. Muat ulang sumber bila saldo berubah.`);
    }
  }
  if (needed !== null && needed > 0n && allQuantitiesValid && total !== needed) errors.push('Total pilihan lot harus sama dengan kebutuhan bahan.');
  return { valid: errors.length === 0, errors, total_quantity_base: allQuantitiesValid ? quantityFromMicros(total) : null };
}

function LotPicker({ context, load, value, onAdd, onAccessLost, disabled, id, readScope }: {
  context: LotContext; load: LotLoader; value: LotAllocation[];
  onAdd: (lot: LotOption) => void; onAccessLost: () => void; disabled: boolean; id: string; readScope: string;
}) {
  const [choice, setChoice] = useState<Choice | null>(null);
  const selectedIds = useMemo(() => new Set(value.map(item => item.lot_id)), [value]);
  const [accessLost, setAccessLost] = useState(false);
  const [pickerVersion, setPickerVersion] = useState(0);
  const contextKey = lotContextKey(context);
  const [readResult, setReadResult] = useState<{ query: string; empty: boolean; failed: boolean } | null>(null);
  const loadChoices: LoadChoices = useCallback(async (query, page, signal) => {
    try {
      const result = await load(query, page, signal, context);
      if (signal.aborted) throw new DOMException('Permintaan dibatalkan', 'AbortError');
      if (result.page !== page || !Array.isArray(result.items) || result.items.length > 20 || typeof result.more !== 'boolean') throw new Error('Kontrak halaman lot tidak sesuai.');
      if (result.items.some(lot => lot.product.value !== context.product_id || lot.warehouse.value !== context.warehouse_id)) throw new Error('Lot tidak sesuai barang atau gudang sumber.');
      if (page === 1) setReadResult({ query, empty: result.items.length === 0 && !result.more, failed: false });
      return { ...result, items: result.items.map(lot => {
        const selected = selectedIds.has(lot.lot_id);
        const available = quantityMicros(lot.available_quantity_base);
        const unavailable = available === null || available <= 0n;
        const origin = lot.origin.kind === 'incoming' ? 'Penerimaan barang' : lot.origin.kind === 'conversion' ? 'Konversi produk' : 'Asal belum diketahui';
        return {
          value: lot.lot_id, label: lot.label,
          description: [origin, lot.origin.number ?? 'Dokumen asal belum diketahui', originDate(lot.origin.document_date, 'Tanggal belum diketahui'), lot.origin.supplier_batch ? 'Batch pemasok ' + lot.origin.supplier_batch : null, `Saldo ${lot.available_quantity_base} ${lot.base_unit}`, selected ? 'Sudah dipilih pada bahan ini' : unavailable ? 'Saldo lot tidak tersedia' : null].filter(Boolean).join(' · '),
          disabled: selected || unavailable, data: lot,
        };
      }) };
    } catch (error) {
      if (!signal.aborted && page === 1) setReadResult({ query, empty: false, failed: true });
      throw error;
    }
  }, [load, contextKey, selectedIds]);
  return <div className="lot-picker">
    <SearchSelect hint="Ketik label lot untuk mencari." key={pickerVersion} id={id} label="Lot bahan" value={choice} onChange={(next, reason) => { setChoice(next); if (reason === 'edit' || reason === 'clear') setReadResult(null); }}
      scope={'conversion-lots:' + contextKey + ':' + readScope} load={loadChoices} disabled={disabled || accessLost}
      onAccessChanged={() => { setAccessLost(true); onAccessLost(); }} />
    <Button type="button" variant="outline-primary" disabled={disabled || accessLost || !choice || selectedIds.has(choice.value)} onClick={() => {
      if (!choice || selectedIds.has(choice.value)) return;
      onAdd(choice.data as LotOption); setChoice(null); setPickerVersion(version => version + 1);
    }}><span aria-hidden="true">＋</span> Tambah lot</Button>
    <p className="lot-help">Cari label lot. Nomor dokumen asal dan batch pemasok ditampilkan pada hasil yang tersedia. Pilih hasil, tekan Tambah lot, lalu isi jumlah yang benar-benar dipakai.</p>
    {!accessLost && readResult?.empty && <p role="status">{readResult.query ? 'Tidak ada lot yang cocok dengan pencarian ini. Kosongkan pencarian untuk melihat semua lot.' : 'Belum ada lot yang tersedia pada konteks ini. Periksa gudang, tanggal dan stok terbaru; saldo belum dapat disimpulkan dari daftar kosong.'}{readResult.query && <Button type="button" variant="link" onClick={() => { setChoice(null); setReadResult(null); setPickerVersion(version => version + 1); }}>Kosongkan pencarian lot</Button>}</p>}
    {!accessLost && readResult?.failed && <p role="status">Daftar lot belum dapat diperiksa. Gunakan Coba lagi pada pilihan lot; isian bahan dan alokasi sebelumnya tetap.</p>}
    {accessLost && <p role="alert">Akses atau perusahaan berubah. Pilihan lama tetap terlihat; buka kembali halaman untuk melanjutkan.</p>}
  </div>;
}

export function LotAllocationEditor({ source, scope, requiredQuantityBase, baseUnit, value, load, onChange, onValidityChange, readOnly = false, id, readScope = 'create', stock }: LotAllocationEditorProps) {
  const generated = useId(); const editorId = id ?? 'lot-allocation-' + generated;
  const context = source && scope.actor_id && scope.company_id && source.product_id && source.warehouse_id ? { ...scope, product_id: source.product_id, warehouse_id: source.warehouse_id, ...(source.date ? { date: source.date } : {}) } : null;
  const contextKey = context ? lotContextKey(context) : null;
  const [lostAccessContext, setLostAccessContext] = useState<string | null>(null);
  const validity = useMemo(() => {
    const checked = allocationValidity(value, contextKey, requiredQuantityBase, baseUnit);
    return lostAccessContext !== null && lostAccessContext === contextKey
      ? { ...checked, valid: false, errors: [...checked.errors, 'Akses berubah. Buka kembali halaman untuk memeriksa hak akses.'] } : checked;
  }, [value, contextKey, requiredQuantityBase, baseUnit, lostAccessContext]);
  const stale = value.some(item => item.source.context_key !== contextKey);
  const needed = quantityMicros(requiredQuantityBase);
  const available = stock?.state === 'ready' && stock.available_quantity_base !== null ? quantityMicros(stock.available_quantity_base) : null;
  const used = stock?.used_quantity_base ? quantityMicros(stock.used_quantity_base) : null;
  const zero = needed === 0n;
  const noStock = available === 0n;
  const sourceHeld = !!stock && (stock.state !== 'ready' || available === null);
  const shortage = available !== null && used !== null && used > available ? quantityFromMicros(used - available) : null;
  const validityCallback = useRef(onValidityChange);
  validityCallback.current = onValidityChange;
  useEffect(() => { validityCallback.current?.(validity); }, [validity]);
  return <section className="lot-conversion lot-allocation receiving-section" aria-labelledby={editorId + '-heading'}>
    <div className="lot-section-heading"><h3 id={editorId + '-heading'}>Lot bahan aktual</h3><span className="lot-readonly-note">{readOnly ? 'Hanya baca' : 'Pilihan draft'}</span></div>
    {source?.label && <p className="lot-source-label">{source.label}</p>}
    <p className="lot-help">Pilih lot barang pada gudang sumber yang sama untuk mencatat asal bahan. Nilai pembukuan tetap mengikuti FIFO atau rata-rata perusahaan. Saldo dan biaya diperiksa kembali oleh server saat Simpan.</p>
    <dl className="lot-quantity-summary"><div><dt>Kebutuhan bahan</dt><dd>{requiredQuantityBase} {baseUnit}</dd></div><div><dt>Total pilihan lot</dt><dd>{validity.total_quantity_base ?? 'Isian belum sah'}{validity.total_quantity_base !== null && ' ' + baseUnit}</dd></div></dl>
    {stale && <p role="alert" className="lot-context-warning">Sumber atau akses berubah. Pilihan sebelumnya tetap ditampilkan dan tidak sah untuk sumber saat ini. Hapus pilihan lama lalu pilih ulang.</p>}
    {zero ? <p role="status">Kebutuhan bahan 0 {baseUnit}; tidak perlu memilih lot.{value.length > 0 && ' Pilihan sebelumnya tetap ditampilkan. Hapus pilihan tersebut untuk melanjutkan tanpa lot.'}</p>
      : needed === null ? <p role="status">Lengkapi jumlah bahan yang sah sebelum memilih lot.</p>
      : stock && <p role="status">{source?.date && 'Tanggal ' + originDate(source.date) + '. '}{noStock ? `Stok siap 0 ${baseUnit}; kebutuhan bahan ini ${requiredQuantityBase} ${baseUnit} belum terpenuhi. Periksa gudang dan tanggal konversi, atau pastikan penerimaan bahan sudah tercatat sebelum mencoba lagi.`
        : stock.state === 'blocked' ? stock.reason || 'Stok belum dapat dipakai pada konteks ini. Periksa ringkasan stok.'
        : stock.state === 'error' ? 'Pilihan lot ditahan sampai pembacaan stok berhasil. Gunakan Periksa stok terbaru atau Coba lagi; saldo tidak dianggap nol.'
        : stock.state === 'pending' ? 'Stok pada gudang dan tanggal ini sedang diperiksa.'
        : sourceHeld ? 'Pilih gudang, formula dan tanggal yang sah, lalu periksa stok sebelum memilih lot.'
        : shortage ? `Stok siap ${stock.available_quantity_base} ${baseUnit}; pemakaian seluruh baris ${stock.used_quantity_base} ${baseUnit}, kurang ${shortage} ${baseUnit}. Periksa jumlah, gudang dan tanggal. Lot yang tersedia tetap dapat ditinjau.`
        : 'Pilih lot yang benar-benar dipakai. Stok belum dicadangkan.'}</p>}
    {!readOnly && !zero && needed !== null && !noStock && !sourceHeld && context && <LotPicker key={contextKey + ':' + readScope} context={context} readScope={readScope} load={load} value={value} disabled={stale} id={editorId + '-picker'} onAccessLost={() => setLostAccessContext(contextKey)} onAdd={lot => {
      if (value.some(item => item.lot_id === lot.lot_id)) return;
      onChange([...value, { lot_id: lot.lot_id, revision: lot.revision, quantity_base: '', source: { ...lot, context_key: contextKey! } }]);
    }} />}
    {!value.length && !zero && needed !== null && !noStock && !sourceHeld && <p className="lot-empty" role="status">Belum ada lot dipilih.{readOnly ? '' : ' Cari label lot pada pilihan di atas.'}</p>}
    <ul className="lot-allocations">
      {value.map((allocation, index) => {
        const rowId = editorId + '-row-' + encodeURIComponent(allocation.lot_id);
        const quantity = quantityMicros(allocation.quantity_base);
        const available = quantityMicros(allocation.source.available_quantity_base);
        const quantityError = quantity === null || quantity <= 0n ? 'Isi jumlah lebih dari nol, maksimal enam desimal.' : available === null || quantity > available ? 'Jumlah melebihi saldo lot yang ditampilkan.' : null;
        const oldContext = allocation.source.context_key !== contextKey;
        return <li key={allocation.lot_id} className={oldContext ? 'lot-allocation-row lot-stale' : 'lot-allocation-row'}>
          <div className="lot-row-heading"><strong>{allocation.source.label}</strong>{!readOnly && <Button type="button" variant="link" aria-label={'Hapus lot ' + allocation.source.label} onClick={() => onChange(value.filter((_, i) => i !== index))}><span aria-hidden="true">×</span> Hapus</Button>}</div>
          <dl className="lot-metadata"><div><dt>Nomor dokumen asal</dt><dd>{allocation.source.origin.number ?? 'Belum diketahui'}</dd></div><div><dt>Tanggal dokumen asal</dt><dd>{originDate(allocation.source.origin.document_date)}</dd></div><div><dt>Tanggal stok diakui</dt><dd>{originDate(allocation.source.origin.stock_recognized_on)}</dd></div><div><dt>Asal lot</dt><dd>{allocation.source.origin.kind === 'incoming' ? 'Penerimaan barang' : allocation.source.origin.kind === 'conversion' ? 'Konversi produk' : 'Belum diketahui'}</dd></div><div><dt>Batch pemasok</dt><dd>{allocation.source.origin.supplier_batch ?? 'Belum diketahui'}</dd></div><div><dt>Saldo saat lot dipilih</dt><dd>{allocation.source.available_quantity_base} {allocation.source.base_unit}</dd></div><div><dt>Jumlah asal lot</dt><dd>{allocation.source.origin_quantity_base} {allocation.source.base_unit}</dd></div><div><dt>Biaya batch asal</dt><dd>{rupiah(allocation.source.origin_operational_cost_minor)}</dd></div><div><dt>Biaya batch pada saldo tersisa</dt><dd>{rupiah(allocation.source.operational_cost_minor)}</dd></div></dl>
          <Form.Group controlId={rowId + '-quantity'}><Form.Label>Jumlah dari lot {allocation.source.label} ({baseUnit})</Form.Label><Form.Control type="text" inputMode="decimal" autoComplete="off" value={allocation.quantity_base} readOnly={readOnly || oldContext}
            aria-invalid={Boolean(quantityError) || oldContext} aria-describedby={rowId + '-note'} onChange={event => onChange(value.map((item, i) => i === index ? { ...item, quantity_base: event.target.value } : item))} />
            <div id={rowId + '-note'} className={quantityError || oldContext ? 'lot-field-error' : 'lot-help'}>{oldContext ? 'Konteks pilihan berubah; hapus lalu pilih ulang.' : quantityError ?? 'Maksimal enam desimal; gunakan titik sebagai pemisah desimal.'}</div>
          </Form.Group>
        </li>;
      })}
    </ul>
    {validity.errors.length > 0 && <div className="lot-validation" role="status"><p>Pilihan lot belum siap:</p><ul>{validity.errors.map(message => <li key={message}>{message}</li>)}</ul></div>}
  </section>;
}
