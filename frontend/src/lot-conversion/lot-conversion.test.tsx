import { useState } from 'react';
import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ChoiceAccessChanged } from '../components/SearchSelect';
import { LotAllocationEditor, allocationValidity, lotContextKey, type LotAllocation, type LotAllocationEditorProps, type LotLoader, type LotOption } from './LotAllocationEditor';
import { CostImpact, type CostImpactData } from './CostImpact';
import { quantityFromMicros, quantityMicros } from './quantity';

const scope = { actor_id: 'actor-a', company_id: 'company-a' };
const source = { product_id: 'sku-a', warehouse_id: 'warehouse-a', label: 'Bahan A · Gudang A' };
const key = lotContextKey({ ...scope, ...source });
const lot: LotOption = { lot_id: 'lot-a', revision: 2, label: 'LOT-A', product: { value: 'sku-a', label: 'Bahan A' }, warehouse: { value: 'warehouse-a', label: 'Gudang A' }, base_unit: 'kg', available_quantity_base: '10.000001', operational_cost_minor: '0', origin_quantity_base: '20', origin_operational_cost_minor: null, origin: { kind: 'incoming', document_id: 'qa-source-a', number: 'QA-PN-A', document_date: '2026-12-01', stock_recognized_on: '2026-12-02', detail_path: null, supplier_batch: null } };
const chosen = (quantity_base = '2', option = lot): LotAllocation => ({ lot_id: option.lot_id, revision: option.revision, quantity_base, source: { ...option, context_key: key } });
const loader: LotLoader = async (_query, page) => ({ page, more: false, items: [lot] });
type HarnessProps = Partial<LotAllocationEditorProps> & { initial?: LotAllocation[] };
function Harness({ initial = [], ...props }: HarnessProps) {
  const [value, setValue] = useState(initial);
  return <><LotAllocationEditor source={source} scope={scope} requiredQuantityBase="2" baseUnit="kg" value={value} load={loader} {...props} onChange={next => { setValue(next); props.onChange?.(next); }} /><output aria-label="Pilihan tersimpan">{JSON.stringify(value)}</output></>;
}
function setup(props: HarnessProps = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } } });
  const view = render(<QueryClientProvider client={client}><Harness {...props} /></QueryClientProvider>);
  return { ...view, client, user: userEvent.setup() };
}

describe('Kuantitas dasar exact', () => {
  it('retains six decimal precision above Number safe integer without rounding', () => {
    const raw = '9007199254740993.000001';
    expect(quantityFromMicros(quantityMicros(raw)!)).toBe(raw);
    expect(quantityFromMicros(quantityMicros('0.000001')! + quantityMicros('0.999999')!)).toBe('1');
  });
  it.each(['1.0000001', '1e3', '-1', '1,25', '1.', ''])('rejects invalid quantity %j without coercion', raw => {
    expect(quantityMicros(raw)).toBeNull();
  });
  it('validates exact total, stock availability, revision and duplicate identities', () => {
    expect(allocationValidity([chosen('0.000001'), chosen('1.999999', { ...lot, lot_id: 'lot-b', label: 'LOT-B' })], key, '2').valid).toBe(true);
    expect(allocationValidity([chosen('11')], key, '11').errors.join(' ')).toContain('melebihi saldo');
    expect(allocationValidity([chosen('1'), chosen('1')], key, '2').errors.join(' ')).toContain('lebih dari sekali');
    expect(allocationValidity([{ ...chosen(), revision: 3 }], key, '2').valid).toBe(false);
  });
});

describe('Editor alokasi lot draft', () => {
  it('formats known origin calendar dates in the row and picker while retaining raw ISO metadata', async () => {
    const dated = { ...lot, origin: { ...lot.origin, document_date: '2026-12-10', stock_recognized_on: '2026-12-11' } };
    const changed = vi.fn(); const { user } = setup({ initial: [chosen('2', dated)], onChange: changed, load: async (_q, page) => ({ page, more: false, items: [dated] }) });
    expect(screen.getByText('10-12-2026')).toBeInTheDocument(); expect(screen.getByText('11-12-2026')).toBeInTheDocument();
    await user.click(screen.getByRole('combobox')); const option = await screen.findByRole('option', { name: /LOT-A/ }); expect(option).toHaveTextContent('10-12-2026'); expect(option).not.toHaveTextContent('2026-12-10');
    const preserved = JSON.parse(screen.getByLabelText('Pilihan tersimpan').textContent!)[0];
    expect(preserved.source.origin.document_date).toBe('2026-12-10'); expect(preserved.source.origin.stock_recognized_on).toBe('2026-12-11'); expect(changed).not.toHaveBeenCalled();
  });
  it('keeps unknown origin calendar dates explicit in the row and picker without inventing an epoch date', async () => {
    const unknown = { ...lot, origin: { ...lot.origin, document_date: null, stock_recognized_on: null } };
    const changed = vi.fn(); const { user, container } = setup({ initial: [chosen('2', unknown)], onChange: changed, load: async (_q, page) => ({ page, more: false, items: [unknown] }) });
    expect(screen.getAllByText('Belum diketahui')).toHaveLength(3);
    await user.click(screen.getByRole('combobox')); expect(await screen.findByRole('option', { name: /LOT-A/ })).toHaveTextContent('Tanggal belum diketahui');
    expect(container.querySelector('.lot-metadata')).not.toHaveTextContent('1970');
    const preserved = JSON.parse(screen.getByLabelText('Pilihan tersimpan').textContent!)[0]; expect(preserved.source.origin.document_date).toBeNull(); expect(preserved.source.origin.stock_recognized_on).toBeNull(); expect(changed).not.toHaveBeenCalled();
  });
  it('adds/removes a lot explicitly, prevents duplicate selection and retains invalid input', async () => {
    const changed = vi.fn(); const validity = vi.fn(); const { user } = setup({ onChange: changed, onValidityChange: validity });
    await user.click(screen.getByRole('combobox', { name: 'Lot bahan' }));
    await user.click(await screen.findByRole('option', { name: /LOT-A/ }));
    await user.click(screen.getByRole('button', { name: 'Tambah lot' }));
    const input = screen.getByRole('textbox', { name: 'Jumlah dari lot LOT-A (kg)' });
    await user.type(input, '2.0000001');
    expect(input).toHaveValue('2.0000001'); expect(input).toHaveAttribute('aria-invalid', 'true');
    expect(changed.mock.lastCall?.[0][0].quantity_base).toBe('2.0000001');
    await user.clear(input); await user.type(input, '2');
    await waitFor(() => expect(validity.mock.lastCall?.[0].valid).toBe(true));
    await user.click(screen.getByRole('combobox', { name: 'Lot bahan' }));
    const already = await screen.findByRole('option', { name: /LOT-A/ });
    expect(already).toHaveAttribute('aria-disabled', 'true');
    await user.click(already); expect(screen.getByRole('button', { name: 'Tambah lot' })).toBeDisabled();
    expect(JSON.parse(screen.getByLabelText('Pilihan tersimpan').textContent!)).toHaveLength(1);
    await user.click(screen.getByRole('button', { name: 'Hapus lot LOT-A' }));
    expect(screen.getByLabelText('Pilihan tersimpan')).toHaveTextContent('[]');
  });
  it('keeps selections and stable input identities across paginated choice searches', async () => {
    const load: LotLoader = async (q, page) => ({ page, more: page === 1 && !q, items: [q ? { ...lot, lot_id: 'lot-q', label: 'LOT-Q' } : page === 1 ? lot : { ...lot, lot_id: 'lot-b', label: 'LOT-B' }] });
    const { user } = setup({ initial: [chosen()], load });
    const quantity = screen.getByRole('textbox', { name: 'Jumlah dari lot LOT-A (kg)' }); const originalId = quantity.id;
    const picker = screen.getByRole('combobox'); await user.click(picker);
    await screen.findByRole('option', { name: /LOT-A/ }); await user.click(screen.getByRole('button', { name: 'Muat pilihan berikutnya' }));
    await user.click(await screen.findByRole('option', { name: /LOT-B/ })); await user.click(screen.getByRole('button', { name: 'Tambah lot' }));
    await user.type(screen.getByRole('combobox'), 'baru'); await screen.findByRole('option', { name: /LOT-Q/ });
    expect(screen.getByRole('textbox', { name: 'Jumlah dari lot LOT-A (kg)' })).toHaveAttribute('id', originalId);
    expect(screen.getByRole('textbox', { name: 'Jumlah dari lot LOT-B (kg)' })).toBeInTheDocument();
  });
  it.each(['company', 'product', 'warehouse'])('retains changed %s context as invalid without sending a silent clear or old selection as valid', async field => {
    const changed = vi.fn(); const validity = vi.fn(); const { rerender, client } = setup({ initial: [chosen()], onChange: changed, onValidityChange: validity });
    await waitFor(() => expect(validity.mock.lastCall?.[0].valid).toBe(true));
    rerender(<QueryClientProvider client={client}><Harness initial={[chosen()]} scope={field === 'company' ? { ...scope, company_id: 'company-b' } : scope} source={field === 'product' ? { ...source, product_id: 'sku-b' } : field === 'warehouse' ? { ...source, warehouse_id: 'warehouse-b' } : source} onChange={changed} onValidityChange={validity} /></QueryClientProvider>);
    await waitFor(() => expect(validity.mock.lastCall?.[0].valid).toBe(false));
    expect(screen.getByRole('alert')).toHaveTextContent('Pilihan sebelumnya tetap ditampilkan');
    expect(screen.getByRole('textbox', { name: 'Jumlah dari lot LOT-A (kg)' })).toHaveValue('2');
    expect(screen.getByRole('textbox', { name: 'Jumlah dari lot LOT-A (kg)' })).toHaveAttribute('readonly');
    expect(changed).not.toHaveBeenCalled();
  });
  it('aborts the old read and passes the current actor/company/product/warehouse context', async () => {
    const calls: { signal: AbortSignal; company: string }[] = [];
    const load: LotLoader = async (_q, page, signal, context) => { calls.push({ signal, company: context.company_id }); return context.company_id === 'company-a' ? new Promise(() => {}) : { page, more: false, items: [{ ...lot, lot_id: 'company-b-lot', label: 'LOT-BETA' }] }; };
    const { user, rerender, client } = setup({ load }); await user.click(screen.getByRole('combobox'));
    await waitFor(() => expect(calls).toHaveLength(1));
    rerender(<QueryClientProvider client={client}><Harness load={load} scope={{ ...scope, company_id: 'company-b' }} /></QueryClientProvider>);
    await waitFor(() => expect(calls[0].signal.aborted).toBe(true));
    await user.click(screen.getByRole('combobox')); await screen.findByRole('option', { name: /LOT-BETA/ });
    expect(calls.at(-1)?.company).toBe('company-b');
  });
  it('preserves allocations and invalidates the editor on read authorization loss', async () => {
    const validity = vi.fn(); const { user } = setup({ initial: [chosen()], onValidityChange: validity, load: async () => { throw new ChoiceAccessChanged(); } });
    await user.click(screen.getByRole('combobox'));
    await waitFor(() => expect(validity.mock.lastCall?.[0].valid).toBe(false));
    expect(screen.getByRole('textbox', { name: 'Jumlah dari lot LOT-A (kg)' })).toHaveValue('2');
    expect(screen.getByRole('button', { name: 'Tambah lot' })).toBeDisabled();
  });
  it('offers read retry without mutating allocations, and is non-interactive for read-only actors', async () => {
    const changed = vi.fn(); const load = vi.fn<LotLoader>().mockRejectedValueOnce(new Error('offline')).mockResolvedValue({ page: 1, more: false, items: [] });
    const { user, rerender, client } = setup({ initial: [chosen()], load, onChange: changed });
    await user.click(screen.getByRole('combobox')); await screen.findByRole('alert'); await user.click(screen.getByRole('button', { name: 'Coba lagi' }));
    await screen.findByText('Tidak ada pilihan yang cocok.'); expect(changed).not.toHaveBeenCalled();
    rerender(<QueryClientProvider client={client}><Harness initial={[chosen()]} load={load} readOnly /></QueryClientProvider>);
    expect(screen.queryByRole('combobox')).not.toBeInTheDocument(); expect(screen.queryByRole('button', { name: /Hapus lot/ })).not.toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: 'Jumlah dari lot LOT-A (kg)' })).toHaveAttribute('readonly');
  });
  it('rejects a catalogue lot from a different product or warehouse rather than making it selectable', async () => {
    const changed = vi.fn(); const { user } = setup({ onChange: changed, load: async (_q, page) => ({ page, more: false, items: [{ ...lot, product: { value: 'sku-other', label: 'Barang lain' } }] }) });
    await user.click(screen.getByRole('combobox'));
    expect(await screen.findByRole('alert')).toHaveTextContent('Pilihan belum dapat dimuat');
    expect(screen.queryByRole('option')).not.toBeInTheDocument(); expect(changed).not.toHaveBeenCalled();
  });
  it('displays unknown historic origin and operational cost without substituting zero', () => {
    setup({ readOnly: true, initial: [chosen('2', { ...lot, operational_cost_minor: null, origin: { kind: 'unidentified', document_id: null, number: null, document_date: null, stock_recognized_on: null, detail_path: null, supplier_batch: null } })] });
    expect(screen.getAllByText('Belum diketahui')).toHaveLength(5);
    expect(screen.getAllByText('Belum dinilai')).toHaveLength(2);
    expect(screen.queryByText('Rp0,00')).not.toBeInTheDocument();
  });
});

describe('Dampak biaya dari server', () => {
  const preview: CostImpactData = { book_method: 'FIFO', book_total_minor: '150000', operational_total_minor: null, difference_minor: null, outputs: [{ id: 'main', label: 'Hasil utama', quantity_base: '6.7', base_unit: 'kg', book_total_minor: '150000', operational_total_minor: null }] };
  it('distinguishes unknown operational values from legitimate zero and never invents variance journals', () => {
    const { rerender } = render(<CostImpact data={preview} />);
    expect(screen.getAllByText('Belum dinilai')).toHaveLength(3);
    expect(screen.getByText('Nilai pembukuan', { selector: '.lot-cost-summary dt' })).toBeInTheDocument();
    expect(screen.getByText('Biaya batch produksi', { selector: '.lot-cost-summary dt' })).toBeInTheDocument();
    expect(screen.getByText('Perbandingan saja; tidak membentuk jurnal selisih.')).toBeInTheDocument();
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
    rerender(<CostImpact data={{ ...preview, operational_total_minor: '0', difference_minor: '-150000', outputs: [{ ...preview.outputs[0], operational_total_minor: '0' }] }} />);
    expect(screen.getAllByText('Rp0,00')).toHaveLength(2); expect(screen.getByText('−Rp1.500,00')).toBeInTheDocument();
    expect(screen.queryByText('Belum dinilai')).not.toBeInTheDocument();
  });
  it('renders nullable per-output allocation and journal values exactly as provided with stale-preview status', () => {
    render(<CostImpact pending data={{ ...preview, book_method: 'AVERAGE', outputs: [{ ...preview.outputs[0], book_total_minor: null }], journal_rows: [{ id: 'r1', account: 'Persediaan', debit_minor: '900719925474099301', credit_minor: '0' }] }} />);
    expect(screen.getByText('Metode rata-rata')).toBeInTheDocument();
    expect(screen.getByText(/Pratinjau sebelumnya/)).toBeInTheDocument();
    expect(within(screen.getByRole('table')).getByText('Rp9.007.199.254.740.993,01')).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Rencana jurnal' })).toHaveAttribute('tabindex', '0');
  });
});
