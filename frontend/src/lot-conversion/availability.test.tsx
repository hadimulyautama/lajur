import { describe, it, expect, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { sharedUsage, remaining, toBase, matchesAvailability, quantityLabel, type Availability, type AvailabilityContext } from './availability';
import { StockReadiness } from './StockReadiness';
import type { Schema } from './api';
const id = (n: number) => n.toString(16).padStart(8, '0') + '-1111-4111-8111-111111111111';
const c: AvailabilityContext = { company_id: id(1), warehouse_id: id(2), date: '2026-12-10', manufactured_product_id: id(3), formula_revision: 1 };
const m: Schema['FormulaMaterial'] = { product: { value: id(4), label: 'Gabah' }, quantity: null, unit: 'karung', base_unit: 'kg', ratio_source: '1', ratio_base: '25' };
const snap = (): Availability => ({ context: c, checked_at: '2026-12-10T12:00:00Z', fingerprint: 'a'.repeat(64), materials: [{ ordinal: 1, product_id: id(4), unit: 'karung', base_unit: 'kg', ratio_source: '1', ratio_base: '25', available_quantity_base: '10000', state: 'ready', reason: null }] });
describe('Independent material quantity oracle', () => {
  it('10 tonnes of gabah consumed by duplicate SKU rows share one capacity, independent of 6700kg output', () => {
    const r = [{ formula: m, quantity: '240' }, { formula: { ...m, unit: 'kg', ratio_base: '1' }, quantity: '4000' }];
    expect(sharedUsage(r).get(id(4))).toBe('10000'); expect(remaining('10000', sharedUsage(r).get(id(4))!)).toBe('0');
    r[1].quantity = '4000.000001'; expect(remaining('10000', sharedUsage(r).get(id(4))!)).toBe('−0.000001');
  });
  it('preserves exact micro-quantities and refuses rounding a one-third unit', () => {
    expect(toBase('0.000001', m)).toBe('0.000025');
    expect(toBase('1', { ...m, ratio_source: '3', ratio_base: '1' })).toBeNull();
    expect(toBase('0.0000001', m)).toBeNull();
    expect(quantityLabel('1234567890123.000001')).toBe('1.234.567.890.123,000001');
  });
  it('invalid or blank sibling is unknown usage rather than zero; SKU groups stay separate', () => {
    const usage = sharedUsage([{ formula: m, quantity: '2' }, { formula: m, quantity: '' }, { formula: { ...m, product: { value: id(5), label: 'Kemasan' } }, quantity: '3' }]);
    expect(usage.get(id(4))).toBeNull(); expect(usage.get(id(5))).toBe('75'); expect(remaining('10000', null)).toBeNull();
  });
  it('does not sum the first page of 20 lots: total comes from the canonical snapshot', () => {
    expect(matchesAvailability(snap(), c, [m])).toBe(true); expect(snap().materials[0].available_quantity_base).toBe('10000');
    expect('lots' in snap()).toBe(false);
  });
  it.each(['company_id', 'warehouse_id', 'date', 'manufactured_product_id', 'formula_revision'] as const)('rejects stale/mis-scoped %s', key => {
    const v = snap(); v.context = { ...c, [key]: key === 'formula_revision' ? 2 : key === 'date' ? '2026-12-09' : id(99) }; expect(matchesAvailability(v, c, [m])).toBe(false);
  });
  it('rejects missing, reordered, stale-ratio and contradictory duplicate SKU capacities', () => {
    const v = snap(); v.materials[0].ratio_base = '20'; expect(matchesAvailability(v, c, [m])).toBe(false);
    const w = snap(); w.materials.push({ ...w.materials[0], ordinal: 2, available_quantity_base: '9000' }); expect(matchesAvailability(w, c, [m, m])).toBe(false);
    expect(matchesAvailability({ ...snap(), materials: [] }, c, [m])).toBe(false);
  });
  it('malformed rows and fingerprints fail closed without throwing', () => {
    expect(matchesAvailability({ ...snap(), materials: [null] }, c, [m])).toBe(false);
    expect(matchesAvailability({ ...snap(), fingerprint: { toString: 'invalid' } }, c, [m])).toBe(false);
  });
  it('blocked is distinct from actual zero and cannot carry positive readiness', () => {
    const v = snap(); v.materials[0] = { ...v.materials[0], state: 'blocked', available_quantity_base: null, reason: 'Periode tertutup.' }; expect(matchesAvailability(v, c, [m])).toBe(true);
    v.materials[0].available_quantity_base = '100'; expect(matchesAvailability(v, c, [m])).toBe(false);
    const z = snap(); z.materials[0].available_quantity_base = '0'; expect(matchesAvailability(z, c, [m])).toBe(true);
  });
});
describe('Inline stock readiness state UI', () => {
  it('distinguishes pending, failed, blocked and verified zero without a loading panel', () => {
    const props = { day: c.date, used: '0', repeated: false, retry: vi.fn(), selected: true, pending: false };
    const { rerender } = render(<StockReadiness {...props} pending />);
    expect(screen.getByRole('status')).toHaveTextContent('Memeriksa stok'); expect(screen.queryByText('0 kg')).not.toBeInTheDocument();
    expect(document.querySelector('.skeleton,.receiving-section')).toBeNull();
    rerender(<StockReadiness {...props} error="Jaringan gagal; jumlah belum diketahui." />); expect(screen.getByRole('alert')).toHaveTextContent('Jaringan gagal'); expect(screen.getByRole('button', { name: 'Coba lagi' })).toBeEnabled();
    rerender(<StockReadiness {...props} material={{ ...snap().materials[0], state: 'blocked', available_quantity_base: null, reason: 'Periode tertutup.' }} />); expect(screen.getByRole('status')).toHaveTextContent('Periode tertutup');
    rerender(<StockReadiness {...props} material={{ ...snap().materials[0], available_quantity_base: '0' }} />); expect(screen.getAllByText('0 kg')).toHaveLength(3);
  });
  it('shows the total usage and negative remainder rather than hiding over-consumption', () => {
    render(<StockReadiness day={c.date} used="10000.000001" repeated material={snap().materials[0]} selected pending={false} retry={vi.fn()} />);
    expect(screen.getByText('10.000,000001 kg')).toBeInTheDocument(); expect(screen.getByText('−0,000001 kg')).toBeInTheDocument();
    expect(screen.getByText(/Pemakaian seluruh baris barang ini melebihi/)).toBeInTheDocument();
  });
});
