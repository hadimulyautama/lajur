import { afterEach, describe, expect, it } from 'vitest';
import { moneyMinor, pending, remember, validCommand, type Command, type EditorSnapshot, type Session } from './api';

const id = (n: number) => n.toString(16).padStart(8, '0') + '-1111-4111-8111-111111111111';
const session: Session = { api_version: '1', actor_id: id(1), company_id: id(2), company_name: 'QA', csrf_token: 'qa', today: '2026-12-10', capabilities: { read: true, write: true } };
const command = (): Command => ({ company_id: id(2), request_id: id(3), event_id: id(4), document_id: id(5), revision: 0, action: 'create', reason: '', fingerprint: null, input: { date: '2026-12-10', warehouse_id: id(10), manufactured_product_id: id(11), formula_revision: 1, reference: '', output: { quantity: '1', unit: 'kg' }, materials: [{ product_id: id(12), unit: 'kg', quantity: '2', lots: [{ lot_id: id(20), revision: 1, quantity_base: '2' }] }], byproducts: [], process_costs: [], book_allocation_basis: '', operational_allocation: null } });
afterEach(() => sessionStorage.clear());
describe('Boundary validation for exact-body recovery', () => {
  it('accepts optional reference/fingerprint/operational allocation without rewriting the command', () => {
    const c = command(); expect(validCommand(c, session)).toBe(true); delete c.fingerprint; delete c.input!.operational_allocation;
    expect(validCommand(c, session)).toBe(true); expect(c).not.toHaveProperty('fingerprint'); expect(c.input).not.toHaveProperty('operational_allocation');
    expect(validCommand(c, session, true)).toBe(false);
  });
  it('rejects injected view/financial fields and mismatched tenant or envelope identities', () => {
    const c = command(); (c.input!.materials[0].lots[0] as unknown as Record<string, unknown>).price_minor = '0'; expect(validCommand(c, session)).toBe(false);
    expect(validCommand({ ...command(), company_id: id(99) }, session)).toBe(false);
    expect(validCommand({ ...command(), event_id: id(3) }, session)).toBe(false);
  });
  it('accepts known zero process/side values while rejecting negative, fractional or missing money', () => {
    expect(moneyMinor('0')).toBe('0'); expect(moneyMinor('0.00')).toBe('0'); expect(moneyMinor('0,01')).toBe('1');
    for (const raw of ['', '-1', '1.001', '1e3', '1,000.00']) expect(moneyMinor(raw)).toBeNull();
    const c = command(); c.input!.process_costs = [{ account: '5100', amount_minor: '0' }]; expect(validCommand(c, session)).toBe(true);
  });
  it('marks corrupted editor metadata as invalid instead of exposing it as a recoverable transaction', () => {
    const c = { ...command(), fingerprint: 'b'.repeat(64) };
    const malformed = { warehouse: { value: id(10), label: 'Gudang QA' }, formula: { product: { value: id(11), label: 'Hasil' }, revision: 1, output: { quantity: null, unit: 'kg' }, materials: null, byproducts: [] }, lots: [[]] } as unknown as EditorSnapshot;
    expect(() => remember(session, c, { label: 'QA', date: c.input!.date, reference: '' }, malformed)).toThrow('Catatan pemulihan');
    sessionStorage.setItem('lajur-lot-conversion-pending:' + session.actor_id + ':' + session.company_id, JSON.stringify({ version: 1, actor_id: session.actor_id, company_id: session.company_id, request_id: c.request_id, event_id: c.event_id, document_id: c.document_id, command: c, display: { label: 'QA', date: c.input!.date, reference: '' }, editor: malformed }));
    expect(pending(session)).toMatchObject({ invalid: true });
  });
});
