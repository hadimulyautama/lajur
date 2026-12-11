import type { components } from '../api/conversion-availability-generated';
import type { Schema } from './api';
import { validQuantity } from './api';
import { quantityFromMicros, quantityMicros } from './quantity';
export type Availability = components['schemas']['Availability'];
export type AvailabilityContext = components['schemas']['Context'];
export type MaterialAvailability = components['schemas']['MaterialAvailability'];
export type UsageRow = { formula: Schema['FormulaMaterial']; quantity: string };

/** Fixed-point quantity only; no costing or rounding up capacity. */
export function toBase(quantity: string, ratio: Pick<Schema['FormulaMaterial'], 'base_unit' | 'ratio_source' | 'ratio_base'> | null): string | null {
  if (!ratio || !validQuantity(quantity) || !validQuantity(ratio.ratio_source, true) || !validQuantity(ratio.ratio_base, true)) return null;
  const q = quantityMicros(quantity)!, from = quantityMicros(ratio.ratio_source)!, to = quantityMicros(ratio.ratio_base)!;
  if ((q * to) % from !== 0n) return null;
  const result = quantityFromMicros(q * to / from);
  return validQuantity(result) ? result : null;
}
export const availabilityKey = (c: AvailabilityContext) => JSON.stringify([c.company_id, c.warehouse_id, c.date, c.manufactured_product_id, c.formula_revision]);
export const availabilityParams = (c: AvailabilityContext) => new URLSearchParams({ warehouse_id: c.warehouse_id, date: c.date, manufactured_product_id: c.manufactured_product_id, formula_revision: String(c.formula_revision) });
const decimal = (v: unknown): v is string => typeof v === 'string' && v.length <= 40 && /^(0|[1-9][0-9]*)(\.[0-9]{1,6})?$/.test(v);
/** Reject mis-scoped, partial, stale-ratio or contradictory responses. A blocked
 * quantity is unknown, not zero; repeated SKU rows share exactly one capacity. */
export function matchesAvailability(value: unknown, context: AvailabilityContext, materials: Schema['FormulaMaterial'][]): value is Availability {
  if (!value || typeof value !== 'object') return false;
  const v = value as Availability;
  if (!v.context || availabilityKey(v.context) !== availabilityKey(context) || typeof v.checked_at !== 'string' || !Number.isFinite(Date.parse(v.checked_at)) || typeof v.fingerprint !== 'string' || !/^[0-9a-f]{64}$/.test(v.fingerprint) || !Array.isArray(v.materials) || v.materials.length !== materials.length || !materials.length || materials.length > 20) return false;
  const seen = new Map<string, string>();
  return v.materials.every((r, i) => {
    const m = materials[i];
    if (!r || typeof r !== 'object') return false;
    if (r.ordinal !== i + 1 || r.product_id !== m.product.value || r.unit !== m.unit || r.base_unit !== m.base_unit || r.ratio_source !== m.ratio_source || r.ratio_base !== m.ratio_base || !validQuantity(r.ratio_source, true) || !validQuantity(r.ratio_base, true)) return false;
    if (r.state === 'ready' ? !decimal(r.available_quantity_base) || r.reason !== null : r.state !== 'blocked' || r.available_quantity_base !== null || typeof r.reason !== 'string' || !r.reason.trim()) return false;
    const proof = JSON.stringify([r.base_unit, r.state, r.available_quantity_base, r.reason]);
    if (seen.has(r.product_id) && seen.get(r.product_id) !== proof) return false;
    seen.set(r.product_id, proof); return true;
  });
}
/** Sum all occurrences in base units. One invalid quantity makes shared usage
 * unknown rather than pretending the row consumes zero. */
export function sharedUsage(rows: UsageRow[]): Map<string, string | null> {
  const sums = new Map<string, bigint | null>(); const units = new Map<string, string>();
  for (const row of rows) {
    const id = row.formula.product.value, base = toBase(row.quantity, row.formula);
    if (units.has(id) && units.get(id) !== row.formula.base_unit) { sums.set(id, null); continue; }
    units.set(id, row.formula.base_unit);
    if (base === null || sums.get(id) === null) sums.set(id, null);
    else sums.set(id, (sums.get(id) ?? 0n) + quantityMicros(base)!);
  }
  return new Map([...sums].map(([id, q]) => [id, q === null ? null : quantityFromMicros(q)]));
}
export function remaining(available: string, used: string | null): string | null {
  if (!decimal(available) || used === null || !decimal(used)) return null;
  return quantityFromMicros(quantityMicros(available)! - quantityMicros(used)!);
}
/** Display strings avoid Number precision loss, including six decimals. */
export function quantityLabel(raw: string): string {
  const [whole, fraction] = raw.split('.');
  return whole.replace(/\B(?=(\d{3})+(?!\d))/g, '.') + (fraction ? ',' + fraction : '');
}
