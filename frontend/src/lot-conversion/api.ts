import type { components } from '../api/lot-conversion-generated';
import { request, ApiError, accessChanged, scope, date } from '../receiving/api';
import { recoveryStore, uuid, type RecoveryScope } from '../components/exactRecovery';
import type { LotDisplaySource } from './LotAllocationEditor';
export { ApiError, accessChanged, scope, date };
export type { InvalidPending } from '../components/exactRecovery';
export type Schema = components['schemas'];
export type Session = Schema['Bootstrap'];
export type Command = Schema['Command'];
export type WriteCommand = Command & { fingerprint: string };
export const PREFIX = '/api/v1/inventory/lot-conversions';
export const call = <T,>(path: string, session: Session | null, signal?: AbortSignal, body?: unknown, writing = false) => request<T>(path, session, signal, body, writing, PREFIX);
export function validSession(value: unknown): value is Session {
  if (!value || typeof value !== 'object') return false;
  const s = value as Session;
  return s.api_version === '1' && uuid(s.actor_id) && uuid(s.company_id) && typeof s.company_name === 'string' && typeof s.csrf_token === 'string' && !!s.csrf_token && typeof s.today === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(s.today) && typeof s.capabilities?.read === 'boolean' && typeof s.capabilities.write === 'boolean';
}
export const validCompanyHint = (value: unknown): value is string => uuid(value);

/** First read has only a shell company hint, never a fabricated Session. Actor,
 * CSRF and capabilities are accepted only from the authenticated response. */
export async function readBootstrap(companyHint: string, signal?: AbortSignal): Promise<Session> {
  if (!validCompanyHint(companyHint)) throw new ApiError({ code: 'conflict', message: 'Identitas perusahaan pada halaman tidak sah. Buka kembali halaman untuk melanjutkan.', fields: [{ field: 'company_id', message: 'Perusahaan halaman belum dapat diverifikasi.' }], request_id: null }, 409);
  let response: Response;
  try { response = await fetch(PREFIX + '/bootstrap', { method: 'GET', credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json', 'X-Lajur-Company': companyHint }, signal }); }
  catch (error) { if (signal?.aborted) throw error; throw new ApiError({ code: 'unavailable', message: 'Akses konversi belum dapat dimuat. Tidak ada transaksi disimpan.', fields: [], request_id: null }, 503); }
  let value: unknown;
  try { value = await response.json(); }
  catch { throw new ApiError({ code: 'unavailable', message: 'Respons akses konversi belum dapat diverifikasi. Tidak ada transaksi disimpan.', fields: [], request_id: null }, 503); }
  if (signal?.aborted) throw new DOMException('Permintaan dibatalkan', 'AbortError');
  if (!response.ok) {
    const failure = value as Partial<Schema['Failure']> | null;
    if (failure && typeof failure.code === 'string' && typeof failure.message === 'string' && Array.isArray(failure.fields)) throw new ApiError(failure as Schema['Failure'], response.status);
    throw new ApiError({ code: 'unavailable', message: 'Akses konversi belum tersedia. Tidak ada transaksi disimpan.', fields: [], request_id: null }, response.status);
  }
  if (!validSession(value)) throw new ApiError({ code: 'unavailable', message: 'Respons akses konversi belum sesuai. Tidak ada transaksi disimpan.', fields: [], request_id: null }, 503);
  if (value.company_id !== companyHint) throw new ApiError({ code: 'conflict', message: 'Perusahaan telah berubah. Buka kembali halaman pada perusahaan yang benar.', fields: [{ field: 'company_id', message: 'Perusahaan respons berbeda dari halaman yang dibuka.' }], request_id: null }, 409);
  return value;
}

export type EditorSnapshot = { warehouse: Schema['Choice']; formula: Schema['Formula']; lots: LotDisplaySource[][] };
export type Pending = {
  version: 1; actor_id: string; company_id: string; request_id: string; event_id: string; document_id: string;
  command: WriteCommand; display: { label: string; date: string; reference: string }; editor?: EditorSnapshot;
  original?: Schema['Detail'];
};
export function validQuantity(value: unknown, positive = false): value is string {
  if (typeof value !== 'string' || !/^(0|[1-9][0-9]{0,9})(\.[0-9]{1,6})?$/.test(value)) return false;
  const [whole, fraction = ''] = value.split('.');
  const n = BigInt(whole) * 1_000_000n + BigInt(fraction.padEnd(6, '0'));
  return n <= 1_000_000_000_000_000n && (!positive || n > 0n);
}
export function validMinor(value: unknown): value is string {
  return typeof value === 'string' && /^(0|[1-9][0-9]{0,14})$/.test(value) && BigInt(value) <= 100_000_000_000_000n;
}
export function moneyMinor(raw: string): string | null {
  if (!/^(0|[1-9][0-9]{0,12})(?:[.,][0-9]{1,2})?$/.test(raw)) return null;
  const [whole, decimals = ''] = raw.replace(',', '.').split('.');
  const value = (BigInt(whole) * 100n + BigInt(decimals.padEnd(2, '0'))).toString();
  return validMinor(value) ? value : null;
}
export function moneyInput(raw: string): string {
  const n = BigInt(raw); return (n / 100n).toString() + '.' + (n % 100n).toString().padStart(2, '0');
}
const text = (value: unknown, max: number, required = true): value is string => typeof value === 'string' && value.length <= max && (!required || !!value.trim());
const revision = (value: unknown): value is number => Number.isInteger(value) && (value as number) > 0 && (value as number) <= 1_000_000;
const exactKeys = (value: object, keys: string[]) => Object.keys(value).every(key => keys.includes(key));

/** Recovery validation protects exact identity/body reuse; the server remains
 * the authority for actor, source ownership, balances, ratios and posting. */
export function validCommand(value: unknown, s: RecoveryScope, writing = false): value is Command {
  if (!value || typeof value !== 'object') return false;
  const c = value as Command;
  if (!exactKeys(c, ['company_id', 'request_id', 'event_id', 'document_id', 'revision', 'action', 'reason', 'fingerprint', 'input']) || c.company_id !== s.company_id || ![c.company_id, c.request_id, c.event_id, c.document_id].every(uuid) || new Set([c.company_id, c.request_id, c.event_id, c.document_id]).size !== 4) return false;
  if (!['create', 'update', 'delete'].includes(c.action) || !Number.isInteger(c.revision) || c.revision < 0 || c.revision > 1_000_000 || (c.action === 'create') !== (c.revision === 0) || !text(c.reason, 240, c.action !== 'create')) return false;
  if (writing ? typeof c.fingerprint !== 'string' || !/^[0-9a-f]{64}$/.test(c.fingerprint) : c.fingerprint != null && (typeof c.fingerprint !== 'string' || !/^[0-9a-f]{64}$/.test(c.fingerprint))) return false;
  if (c.action === 'delete') return c.input === null;
  const i = c.input;
  if (!i || !exactKeys(i, ['warehouse_id', 'date', 'manufactured_product_id', 'formula_revision', 'reference', 'output', 'materials', 'process_costs', 'byproducts', 'book_allocation_basis', 'operational_allocation']) || !uuid(i.warehouse_id) || !uuid(i.manufactured_product_id) || !revision(i.formula_revision) || !/^\d{4}-\d{2}-\d{2}$/.test(i.date) || !text(i.reference, 240, false) || !i.output || !exactKeys(i.output, ['quantity', 'unit']) || !validQuantity(i.output.quantity, true) || !text(i.output.unit, 80)) return false;
  if (!Array.isArray(i.materials) || !i.materials.length || i.materials.length > 20 || !i.materials.some(m => validQuantity(m?.quantity, true))) return false;
  let count = 0;
  for (const m of i.materials) {
    if (!m || !exactKeys(m, ['product_id', 'unit', 'quantity', 'lots']) || !uuid(m.product_id) || !text(m.unit, 80) || !validQuantity(m.quantity) || !Array.isArray(m.lots) || (BigInt(m.quantity.replace('.', '').replace(/^0+$/, '0')) === 0n) !== (m.lots.length === 0)) return false;
    count += m.lots.length; if (count > 100 || new Set(m.lots.map(l => l?.lot_id)).size !== m.lots.length) return false;
    if (m.lots.some(l => !l || !exactKeys(l, ['lot_id', 'revision', 'quantity_base']) || !uuid(l.lot_id) || !revision(l.revision) || !validQuantity(l.quantity_base, true))) return false;
  }
  if (!Array.isArray(i.process_costs) || i.process_costs.length > 20 || i.process_costs.some(p => !p || !exactKeys(p, ['account', 'amount_minor']) || !text(p.account, 240) || !validMinor(p.amount_minor)) || i.process_costs.reduce((sum, p) => sum + BigInt(p.amount_minor), 0n) > 100_000_000_000_000n) return false;
  if (!Array.isArray(i.byproducts) || i.byproducts.length > 20 || !text(i.book_allocation_basis, 480, i.byproducts.length > 0)) return false;
  const outputs = new Set([i.manufactured_product_id]);
  for (const b of i.byproducts) {
    if (!b || !exactKeys(b, ['product_id', 'unit', 'quantity', 'book_value_minor']) || !uuid(b.product_id) || outputs.has(b.product_id) || !text(b.unit, 80) || !validQuantity(b.quantity) || !validMinor(b.book_value_minor) || /^0(?:\.0+)?$/.test(b.quantity) && b.book_value_minor !== '0') return false;
    outputs.add(b.product_id);
  }
  const a = i.operational_allocation;
  if (a != null) {
    if (!a || !exactKeys(a, ['basis', 'side_values']) || !text(a.basis, 480) || !Array.isArray(a.side_values) || a.side_values.length !== i.byproducts.length || new Set(a.side_values.map(v => v?.product_id)).size !== a.side_values.length) return false;
    if (a.side_values.some(v => !v || !exactKeys(v, ['product_id', 'amount_minor']) || !i.byproducts.some(b => b.product_id === v.product_id && (!/^0(?:\.0+)?$/.test(b.quantity) || v.amount_minor === '0')) || !validMinor(v.amount_minor))) return false;
  }
  return true;
}
function valid(value: unknown, s: RecoveryScope): value is Pending {
  if (!value || typeof value !== 'object') return false;
  const p = value as Pending;
  if (p.version !== 1 || p.actor_id !== s.actor_id || p.company_id !== s.company_id || !validCommand(p.command, s, true) || p.request_id !== p.command.request_id || p.event_id !== p.command.event_id || p.document_id !== p.command.document_id) return false;
  if (p.command.action !== 'create' && (!p.original || p.original.summary?.document_id !== p.document_id || p.original.summary?.revision !== p.command.revision || !p.original.input || p.command.input && p.command.input.date !== p.original.input.date)) return false;
  const input = p.command.input ?? p.original?.input;
  if (!input || !p.display || !text(p.display.label, 240) || p.display.date !== input.date || p.display.reference !== input.reference) return false;
  if (p.command.action === 'delete') return p.editor === undefined;
  if (!p.editor || p.editor.warehouse?.value !== input.warehouse_id || !text(p.editor.warehouse.label, 500) || p.editor.formula?.product?.value !== input.manufactured_product_id || !text(p.editor.formula.product.label, 500) || p.editor.formula.revision !== input.formula_revision || !p.editor.formula.output || p.editor.formula.output.unit !== input.output.unit || p.editor.formula.output.quantity !== null && !validQuantity(p.editor.formula.output.quantity) || !Array.isArray(p.editor.formula.materials) || p.editor.formula.materials.length !== input.materials.length || !Array.isArray(p.editor.lots) || p.editor.lots.length !== input.materials.length) return false;
  if (p.editor.formula.materials.some((m, index) => !m || m.product?.value !== input.materials[index].product_id || !text(m.product.label, 500) || m.unit !== input.materials[index].unit || !text(m.base_unit, 80) || !validQuantity(m.ratio_source, true) || !validQuantity(m.ratio_base, true) || m.quantity !== null && !validQuantity(m.quantity))) return false;
  const nullableText = (v: unknown, max: number) => v === null || text(v, max, false);
  const nullableDay = (v: unknown) => v === null || typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v);
  return p.editor.lots.every((lots, index) => Array.isArray(lots) && lots.length === input.materials[index].lots.length && lots.every((lot, j) => lot && lot.lot_id === input.materials[index].lots[j].lot_id && lot.revision === input.materials[index].lots[j].revision && lot.product?.value === input.materials[index].product_id && text(lot.product.label, 500) && lot.warehouse?.value === input.warehouse_id && text(lot.warehouse.label, 500) && [JSON.stringify([s.actor_id, s.company_id, input.materials[index].product_id, input.warehouse_id]), ...(p.command.action === 'create' ? [JSON.stringify([s.actor_id, s.company_id, input.materials[index].product_id, input.warehouse_id, input.date])] : [])].includes(lot.context_key) && text(lot.label, 500) && text(lot.base_unit, 80) && validQuantity(lot.available_quantity_base) && lot.origin && ['incoming', 'conversion', 'unidentified'].includes(lot.origin.kind) && (lot.origin.document_id === null || uuid(lot.origin.document_id)) && nullableText(lot.origin.number, 500) && nullableDay(lot.origin.document_date) && nullableDay(lot.origin.stock_recognized_on) && nullableText(lot.origin.detail_path, 1400) && nullableText(lot.origin.supplier_batch, 500) && validQuantity(lot.origin_quantity_base) && (lot.operational_cost_minor === null || validMinor(lot.operational_cost_minor)) && (lot.origin_operational_cost_minor === null || validMinor(lot.origin_operational_cost_minor))));
}
const store = recoveryStore<Pending>('lajur-lot-conversion-pending', valid);
export const pending = store.pending;
export const forget = store.forget;
export function remember(session: Session, command: WriteCommand, display: Pending['display'], editor?: EditorSnapshot, original?: Schema['Detail']): Pending {
  return store.remember(session, { version: 1, actor_id: session.actor_id, company_id: session.company_id, request_id: command.request_id, event_id: command.event_id, document_id: command.document_id, command, display, ...(editor ? { editor } : {}), ...(original ? { original } : {}) });
}
export function matchApplied(value: unknown, c: Command): value is Schema['Applied'] {
  if (!value || typeof value !== 'object') return false;
  const a = value as Schema['Applied'];
  return a.document_id === c.document_id && a.event_id === c.event_id && a.revision === c.revision + 1 && typeof a.number === 'string' && !!a.number && typeof a.replayed === 'boolean';
}
export function unknownWrite(error: unknown): boolean {
  return !(error instanceof ApiError) || error.detail.code === 'write_unknown' || error.detail.code === 'duplicate_request' || error.status >= 500;
}
