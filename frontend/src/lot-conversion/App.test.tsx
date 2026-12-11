import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { createMemoryRouter, RouterProvider } from 'react-router-dom';
import { LotConversionApplication, LotConversionForm, LotConversionRecovery, baseQuantity, editorFromDetail, type LotConversionFormProps } from './App';
import { PREFIX, forget, pending, remember, type Command, type Pending, type Schema, type Session } from './api';
import { lotContextKey, type LotDisplaySource } from './LotAllocationEditor';

const id = (n: number) => n.toString(16).padStart(8, '0') + '-1111-4111-8111-111111111111';
const session: Session = { api_version: '1', actor_id: id(1), company_id: id(2), company_name: 'Perusahaan QA', csrf_token: 'qa-csrf', today: '2026-12-09', capabilities: { read: true, write: true } };
const warehouse = { value: id(10), label: 'Gudang contoh' }, product = { value: id(11), label: 'Beras QA' }, materialProduct = { value: id(12), label: 'Gabah QA' };
const formula: Schema['Formula'] = { product, revision: 2, output: { quantity: '6.7', unit: 'kg' }, materials: [{ product: materialProduct, quantity: '10', unit: 'kg', base_unit: 'kg', ratio_source: '1', ratio_base: '1' }], byproducts: [] };
const lot: LotDisplaySource = { lot_id: id(20), revision: 3, product: materialProduct, warehouse, label: 'LOT-QA', base_unit: 'kg', available_quantity_base: '100', operational_cost_minor: null, origin_quantity_base: '100', origin_operational_cost_minor: null, origin: { kind: 'unidentified', document_id: null, number: null, document_date: null, stock_recognized_on: null, detail_path: null, supplier_batch: null }, context_key: lotContextKey({ actor_id: session.actor_id, company_id: session.company_id, product_id: materialProduct.value, warehouse_id: warehouse.value, date: session.today }) };
const input: Schema['Input'] = { warehouse_id: warehouse.value, date: session.today, manufactured_product_id: product.value, formula_revision: 2, reference: 'QA konversi', output: { quantity: '6.7', unit: 'kg' }, materials: [{ product_id: materialProduct.value, unit: 'kg', quantity: '10', lots: [{ lot_id: lot.lot_id, revision: lot.revision, quantity_base: '10' }] }], process_costs: [], byproducts: [], book_allocation_basis: '', operational_allocation: null };
const exact: Pending['command'] = { company_id: session.company_id, request_id: id(3), event_id: id(4), document_id: id(5), revision: 0, action: 'create', reason: '', fingerprint: 'a'.repeat(64), input };
const draft: Pending = { version: 1, actor_id: session.actor_id, company_id: session.company_id, request_id: exact.request_id, event_id: exact.event_id, document_id: exact.document_id, command: exact, display: { label: product.label, date: input.date, reference: input.reference }, editor: { warehouse, formula, lots: [[lot]] } };
const preview = (c: Command): Schema['Preview'] => ({ fingerprint: 'b'.repeat(64), action: c.action, date: c.input!.date, warehouse, policy: { id: id(40), revision: 1, method: 'FIFO' }, materials: c.input!.materials.map((m, i) => ({ ordinal: i, product: materialProduct, quantity: m.quantity, unit: m.unit, base_unit: 'kg', quantity_base: m.quantity, ratio_source: '1', ratio_base: '1', lots: m.lots.map(l => ({ ...l, label: lot.label, available_before_quantity_base: '100', available_after_quantity_base: '90', operational_cost_minor: null })), operational_cost_minor: null, book_value_minor: '50000' })), outputs: [{ product, quantity: c.input!.output.quantity, unit: 'kg', base_unit: 'kg', quantity_base: c.input!.output.quantity, book_value_minor: '50000', operational_cost_minor: null }, ...c.input!.byproducts.map(b => ({ product: { value: b.product_id, label: 'Bekatul QA' }, quantity: b.quantity, unit: b.unit, base_unit: b.unit, quantity_base: b.quantity, book_value_minor: b.book_value_minor, operational_cost_minor: null }))], material_book_value_minor: '50000', process_cost_minor: '0', book_total_minor: '50000', operational_cost_minor: null, difference_minor: null, journal: [{ account: '1400', label: 'Persediaan hasil', debit_minor: '50000', credit_minor: '0' }, { account: '1401', label: 'Persediaan bahan', debit_minor: '0', credit_minor: '50000' }], reversal_journal: [], blockers: [], message: 'Dampak dihitung server' });
const ack = (c: Command): Schema['Applied'] => ({ document_id: c.document_id, event_id: c.event_id, revision: c.revision + 1, number: 'KV-QA-1', replayed: false });
const original: Schema['Detail'] = { summary: { document_id: exact.document_id, event_id: exact.event_id, revision: 1, number: 'KV-QA-ASAL', date: input.date, warehouse, product, quantity: input.output.quantity, unit: input.output.unit, status: 'active', reference: input.reference, detail_path: '/manufaktur/konversi/dokumen/' + exact.document_id }, input, preview: preview(exact), actions: { update: { allowed: true, reason: null }, delete: { allowed: true, reason: null } }, editor_lots: [[{ ...lot, revision: 4, available_quantity_base: '110' }]] };
const response = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status, headers: { 'Content-Type': 'application/json' } });
type RequestRecord = { path: string; body?: Command; init: RequestInit | undefined };
function mockHttp(handler?: (request: RequestRecord) => Response | Promise<Response> | undefined) {
  const calls: RequestRecord[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const request = { path: url.replace(PREFIX, ''), body: init?.body ? JSON.parse(String(init.body)) as Command : undefined, init }; calls.push(request);
    const custom = handler?.(request); if (custom !== undefined) return await custom;
    if (request.path === '/bootstrap') return response(session);
    if (request.path === '/preview') { const p = preview(request.body!.input ? request.body! : { ...request.body!, input }); return response(request.body!.action === 'create' ? p : { ...p, reversal_journal: [{ account: '1401', label: 'Bahan kembali', debit_minor: '50000', credit_minor: '0' }, { account: '1400', label: 'Hasil dibalik', debit_minor: '0', credit_minor: '50000' }] }); }
    if (request.path === '/apply') return response(ack(request.body!));
    if (request.path.startsWith('/formulas/')) return response(formula);
    if (request.path.startsWith('/warehouses?')) return response({ items: [warehouse, { value: id(15), label: 'Gudang kedua' }], pagination: { page: 1, per_page: 20, more: false, total: 2 } });
    if (request.path.startsWith('/documents?')) return response({ items: [], pagination: { page: 1, per_page: 20, more: false, total: 0 } });
    if (request.path === '/documents/' + exact.document_id) return response(original);
    if (request.path.startsWith('/documents/' + exact.document_id + '/lots?')) return response({ items: [{ ...lot, lot_id: id(21), label: 'LOT-KOREKSI', revision: 2 }], pagination: { page: 1, per_page: 20, more: false, total: 1 } });
    if (request.path.startsWith('/documents/' + exact.document_id + '/history?')) return response({ items: [], pagination: { page: 1, per_page: 20, more: false, total: 0 } });
    if (request.path.startsWith('/availability?')) { const params = new URLSearchParams(request.path.split('?')[1]); return response({ context: { company_id: session.company_id, warehouse_id: params.get('warehouse_id'), date: params.get('date'), manufactured_product_id: params.get('manufactured_product_id'), formula_revision: Number(params.get('formula_revision')) }, checked_at: '2026-12-09T00:00:00Z', fingerprint: 'c'.repeat(64), materials: formula.materials.map((m, i) => ({ ordinal: i + 1, product_id: m.product.value, unit: m.unit, base_unit: m.base_unit, ratio_source: m.ratio_source, ratio_base: m.ratio_base, available_quantity_base: '100', state: 'ready', reason: null })) }); }
    throw new Error('Unexpected HTTP fixture ' + request.path);
  }));
  return calls;
}
function setup(element: React.ReactElement, path = '/baru') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false }, mutations: { retry: false } } });
  const router = createMemoryRouter([{ path: '*', element: <QueryClientProvider client={client}>{element}</QueryClientProvider> }], { initialEntries: [path] });
  const rendered = render(<RouterProvider router={router} />);
  return { ...rendered, client, router, user: userEvent.setup() };
}
function formSetup(props: Partial<LotConversionFormProps> = {}) {
  const applied = vi.fn(), uncertain = vi.fn(), cancelled = vi.fn(), access = vi.fn();
  return { ...setup(<LotConversionForm session={session} draft={draft} onApplied={applied} onUncertain={uncertain} onCancel={cancelled} onAccessLost={access} {...props} />), applied, uncertain, cancelled, access };
}
const ready = async () => waitFor(() => expect(screen.getByRole('button', { name: 'Simpan Konversi' })).toBeEnabled());

beforeEach(() => { sessionStorage.clear(); vi.stubGlobal('matchMedia', vi.fn(() => ({ matches: false, addEventListener: vi.fn(), removeEventListener: vi.fn() }))); vi.spyOn(window, 'confirm').mockReturnValue(true); });
afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe('Konversi lot create via HTTP contract (mock)', () => {
  it('converts only snapshot quantities exactly and rejects precision loss', () => {
    expect(baseQuantity('60', { base_unit: 'kg', ratio_source: '1', ratio_base: '25' })).toBe('1500');
    expect(baseQuantity('1', { base_unit: 'kg', ratio_source: '3', ratio_base: '1' })).toBeNull();
    expect(baseQuantity('1', null)).toBeNull();
  });
  it('shows inline server costs then sends one exact command without view metadata or a browser lot price', async () => {
    const calls = mockHttp(); const { user, applied } = formSetup(); await ready();
    expect(screen.getByText('Nilai pembukuan', { selector: '.lot-cost-summary dt' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Simpan Konversi' })); await waitFor(() => expect(applied).toHaveBeenCalledOnce());
    const writes = calls.filter(c => c.path === '/apply'); expect(writes).toHaveLength(1);
    expect(writes[0].body?.input).toEqual(input); expect(writes[0].body?.fingerprint).toBe('b'.repeat(64));
    expect(Object.keys(writes[0].body!.input!.materials[0].lots[0]).sort()).toEqual(['lot_id', 'quantity_base', 'revision']);
    expect(writes[0].init?.headers).toMatchObject({ 'X-Lajur-Company': session.company_id, 'X-CSRF-Token': session.csrf_token });
    expect(pending(session)).toBeNull();
  });
  it('holds duplicate clicks and Batal while one apply is unresolved', async () => {
    let finish: ((response: Response) => void) | undefined;
    const calls = mockHttp(r => r.path === '/apply' ? new Promise(resolve => { finish = resolve; }) : undefined);
    const { user, applied } = formSetup(); await ready(); await user.dblClick(screen.getByRole('button', { name: 'Simpan Konversi' }));
    expect(calls.filter(c => c.path === '/apply')).toHaveLength(1); expect(screen.getByRole('button', { name: 'Batal' })).toBeDisabled();
    expect(pending(session)).not.toBeNull(); const sent = calls.find(c => c.path === '/apply')!.body!;
    await act(async () => finish!(response(ack(sent)))); await waitFor(() => expect(applied).toHaveBeenCalledOnce());
  });
  it('retains fields and lot allocations on a known server validation rejection', async () => {
    const calls = mockHttp(r => r.path === '/apply' ? response({ code: 'validation', message: 'Periksa bahan aktual.', fields: [{ field: 'input.materials.0.quantity', message: 'Bahan tidak cocok.' }], request_id: r.body!.request_id }, 400) : undefined);
    const { user, applied, uncertain } = formSetup(); await ready(); await user.click(screen.getByRole('button', { name: 'Simpan Konversi' }));
    await screen.findByText('Periksa bahan aktual.'); expect(screen.getByLabelText('Referensi')).toHaveValue('QA konversi'); expect(screen.getByRole('textbox', { name: 'Jumlah dari lot LOT-QA (kg)' })).toHaveValue('10');
    expect(applied).not.toHaveBeenCalled(); expect(uncertain).not.toHaveBeenCalled(); expect(pending(session)).toBeNull(); expect(calls.filter(c => c.path === '/apply')).toHaveLength(1);
  });
  it('keeps a stale warehouse allocation visible and invalid without posting or silently clearing', async () => {
    const calls = mockHttp(); const { user } = formSetup(); await ready();
    await user.click(screen.getByRole('combobox', { name: 'Gudang' })); await user.click(await screen.findByRole('option', { name: 'Gudang kedua' }));
    expect(screen.getByRole('textbox', { name: 'Jumlah dari lot LOT-QA (kg)' })).toHaveValue('10'); expect(screen.getByText(/Pilihan sebelumnya tetap ditampilkan/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Simpan Konversi' })).toBeDisabled(); expect(calls.filter(c => c.path === '/apply')).toHaveLength(0);
  });
  it('preserves stale costs while holding Simpan until the new exact preview completes and ignores an old response', async () => {
    let latest: ((value: Response) => void) | undefined;
    const calls = mockHttp(r => r.path === '/preview' && r.body!.input!.reference !== 'QA konversi' ? new Promise(resolve => { latest = resolve; }) : undefined);
    const { user } = formSetup(); await ready(); const reference = screen.getByLabelText('Referensi'); await user.type(reference, ' B');
    expect(screen.getByRole('button', { name: 'Simpan Konversi' })).toBeDisabled();
    await waitFor(() => expect(latest).toBeDefined()); expect(screen.getByText(/Pratinjau sebelumnya/)).toBeInTheDocument();
    const last = calls.filter(c => c.path === '/preview').at(-1)!;
    await act(async () => latest!(response(preview(last.body!)))); await ready();
    expect(calls.filter(c => c.path === '/apply')).toHaveLength(0);
  });
  it('blocks apply on server blockers and shows readable field errors', async () => {
    const calls = mockHttp(r => r.path === '/preview' ? response({ ...preview(r.body!), blockers: [{ field: 'input.materials.0.lots', code: 'insufficient_source', message: 'Saldo lot tidak cukup.' }] }) : undefined);
    formSetup(); await screen.findByText('Saldo lot tidak cukup.'); expect(screen.getByRole('button', { name: 'Simpan Konversi' })).toBeDisabled(); expect(screen.getByText('Bahan 1:', { selector: 'strong' })).toBeInTheDocument(); expect(calls.filter(c => c.path === '/apply')).toHaveLength(0);
  });
  it('Batal never applies or creates a recovery receipt', async () => {
    const calls = mockHttp(); const { user, cancelled } = formSetup(); await ready(); await user.type(screen.getByLabelText('Referensi'), ' changed'); await user.click(screen.getByRole('button', { name: 'Batal' }));
    expect(cancelled).toHaveBeenCalledOnce(); expect(calls.filter(c => ['/apply', '/cancel'].includes(c.path))).toHaveLength(0); expect(pending(session)).toBeNull();
  });
  it('does not transmit when exact recovery cannot be persisted and retains all input', async () => {
    const calls = mockHttp(); const { user } = formSetup(); await ready(); vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('quota'); });
    await user.click(screen.getByRole('button', { name: 'Simpan Konversi' })); await screen.findByText(/Pemulihan browser belum dapat disimpan/);
    expect(screen.getByLabelText('Referensi')).toHaveValue('QA konversi'); expect(calls.filter(c => c.path === '/apply')).toHaveLength(0);
  });
  it('retains absent formula reference quantities as empty, requiring actual quantities rather than fabricating zero', async () => {
    const emptyReference: Schema['Formula'] = { ...formula, output: { ...formula.output, quantity: null }, materials: [{ ...formula.materials[0], quantity: null }] };
    const calls = mockHttp(r => r.path.startsWith('/formulas/') ? response(emptyReference) : r.path.startsWith('/formulas?') ? response({ items: [product], pagination: { page: 1, per_page: 20, total: 1, more: false } }) : undefined);
    const { user } = formSetup({ draft: undefined });
    await user.click(screen.getByRole('combobox', { name: 'Produk dan formula' })); await user.click(await screen.findByRole('option', { name: product.label })); await screen.findByLabelText('Jumlah bahan 1 (kg)');
    expect(screen.getByLabelText('Hasil utama aktual (kg)')).toHaveValue(''); expect(screen.getByLabelText('Jumlah bahan 1 (kg)')).toHaveValue('');
    expect(screen.getByText(/Snapshot satuan: 1 kg = 1 kg/)).toBeInTheDocument(); expect(calls.filter(c => c.path === '/preview')).toHaveLength(0);
  });
  it('keeps book byproduct values distinct and leaves unallocated operational values null', async () => {
    const sideInput: Schema['Input'] = { ...input, byproducts: [{ product_id: id(30), unit: 'kg', quantity: '1', book_value_minor: '0' }], book_allocation_basis: 'QA dasar buku', operational_allocation: null };
    const sideDraft = { ...draft, command: { ...exact, input: sideInput } };
    const calls = mockHttp(); formSetup({ draft: sideDraft }); await ready();
    const request = calls.find(c => c.path === '/preview')!.body!;
    expect(request.input!.byproducts[0].book_value_minor).toBe('0'); expect(request.input!.operational_allocation).toBeNull();
    expect(screen.getByText('Biaya batch per hasil belum ditetapkan. Nilai pembukuan tetap dihitung oleh server.')).toBeInTheDocument();
  });
});

describe('Pemulihan exact tanpa POST otomatis (HTTP mock)', () => {
  it('persists an uncertain apply, checks status once, and only replays the same body after explicit action', async () => {
    const calls = mockHttp(r => r.path === '/apply' ? Promise.reject(new Error('connection lost')) : r.path.startsWith('/requests/') ? response({ code: 'not_found', message: 'Belum ditemukan; hasil belum pasti.', fields: [], request_id: exact.request_id }, 404) : undefined);
    const { user, uncertain, unmount } = formSetup(); await ready(); await user.click(screen.getByRole('button', { name: 'Simpan Konversi' })); await waitFor(() => expect(uncertain).toHaveBeenCalledOnce());
    const saved = pending(session); expect(saved && !('invalid' in saved)).toBe(true); const firstBody = calls.find(c => c.path === '/apply')!.body!;
    unmount(); const resolved = vi.fn(); setup(<LotConversionRecovery session={session} value={saved as Pending} resolved={resolved} cancelled={vi.fn()} access={vi.fn()} />);
    await screen.findByText('Belum ditemukan; hasil belum pasti.'); expect(calls.filter(c => c.path === '/apply')).toHaveLength(1);
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => { const body = JSON.parse(String(init?.body)) as Command; calls.push({ path: url.replace(PREFIX, ''), init, body }); return response({ ...ack(body), replayed: true }); }));
    await user.click(screen.getByRole('button', { name: 'Kirim ulang yang sama' })); await waitFor(() => expect(resolved).toHaveBeenCalledOnce());
    expect(calls.filter(c => c.path === '/apply')[1].body).toEqual(firstBody);
  });
  it('does not accept a mismatched status receipt or clear the pending identity', async () => {
    remember(session, exact, draft.display, draft.editor);
    const calls = mockHttp(r => r.path.startsWith('/requests/') ? response({ ...ack(exact), event_id: id(99) }) : undefined);
    const resolved = vi.fn(); setup(<LotConversionRecovery session={session} value={draft} resolved={resolved} cancelled={vi.fn()} access={vi.fn()} />);
    await screen.findByText('Bukti transaksi tidak sesuai. Pengiriman baru tetap ditahan.'); expect(resolved).not.toHaveBeenCalled(); expect(pending(session)).not.toBeNull(); expect(calls.filter(c => c.path === '/apply')).toHaveLength(0);
  });
  it('closes only the original exact request before restoring editable input', async () => {
    const calls = mockHttp(r => r.path.startsWith('/requests/') ? response({ code: 'not_found', message: 'Belum tercatat.', fields: [], request_id: exact.request_id }, 404) : r.path === '/cancel' ? response({ state: 'cancelled', request_id: exact.request_id }) : undefined);
    const cancelled = vi.fn(); const { user } = setup(<LotConversionRecovery session={session} value={draft} resolved={vi.fn()} cancelled={cancelled} access={vi.fn()} />); await screen.findByText('Belum tercatat.');
    await user.click(screen.getByRole('button', { name: 'Perbaiki isian' })); await waitFor(() => expect(cancelled).toHaveBeenCalledWith(draft));
    expect(calls.find(c => c.path === '/cancel')!.body).toEqual(exact); expect(calls.filter(c => c.path === '/apply')).toHaveLength(0);
  });
});

describe('Aplikasi pembacaan (HTTP mock)', () => {
  it('renders the shell before bootstrap, uses bounded default20 pages and exposes only create in this slice', async () => {
    const calls = mockHttp(); const { user } = setup(<LotConversionApplication parent={session} />, '/');
    expect(screen.getByRole('heading', { name: 'Konversi Produk' })).toBeInTheDocument(); await screen.findByText('Belum ada konversi yang cocok.');
    expect(screen.getByRole('combobox', { name: 'Jumlah per halaman' })).toHaveValue('20'); expect(calls.some(c => c.path.includes('per_page=20'))).toBe(true);
    await user.selectOptions(screen.getByRole('combobox', { name: 'Jumlah per halaman' }), '50'); await waitFor(() => expect(calls.some(c => c.path.includes('per_page=50'))).toBe(true));
    await user.click(screen.getByRole('button', { name: 'Tambah Konversi' })); expect(screen.getByRole('heading', { name: 'Konversi produk berdasarkan lot' })).toBeInTheDocument();
    expect(calls.filter(c => c.path === '/apply')).toHaveLength(0);
  });
});

describe('Ubah/Hapus konversi melalui kontrak HTTP (mock)', () => {
  it('updates the existing document/revision using current server lot revision, immutable date and a required reason', async () => {
    const calls = mockHttp(); const { user, applied } = formSetup({ stored: original, action: 'update', editor: editorFromDetail(original, session) });
    expect(screen.getByLabelText('Tanggal konversi')).toHaveAttribute('readonly');
    expect(screen.getByRole('combobox', { name: 'Gudang' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Simpan Perubahan' })).toBeDisabled();
    await user.type(screen.getByLabelText('Alasan koreksi'), 'Koreksi hasil aktual');
    await user.clear(screen.getByLabelText('Hasil utama aktual (kg)')); await user.type(screen.getByLabelText('Hasil utama aktual (kg)'), '6.5');
    await waitFor(() => expect(screen.getByRole('button', { name: 'Simpan Perubahan' })).toBeEnabled());
    expect(screen.getByRole('region', { name: 'Jurnal asal (tetap tercatat)' })).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'Rencana pembalik dari server' })).toHaveTextContent('Bahan kembali');
    await user.click(screen.getByRole('button', { name: 'Simpan Perubahan' })); await waitFor(() => expect(applied).toHaveBeenCalledOnce());
    const sent = calls.find(c => c.path === '/apply')!.body!;
    expect(sent.action).toBe('update'); expect(sent.document_id).toBe(original.summary.document_id); expect(sent.revision).toBe(1);
    expect(sent.event_id).not.toBe(original.summary.event_id); expect(sent.input!.date).toBe(original.input.date);
    expect(sent.input!.output.quantity).toBe('6.5'); expect(sent.input!.materials[0].lots[0].revision).toBe(4); expect(sent.reason).toBe('Koreksi hasil aktual');
  });
  it('loads extra correction choices from the document/revision endpoint, never the create catalogue', async () => {
    const calls = mockHttp(); const { user } = formSetup({ stored: original, action: 'update', editor: editorFromDetail(original, session) });
    await user.click(screen.getByRole('combobox', { name: 'Lot bahan' })); await screen.findByRole('option', { name: /LOT-KOREKSI/ });
    expect(calls.some(c => c.path.startsWith('/documents/' + original.summary.document_id + '/lots?') && c.path.includes('document_revision=1'))).toBe(true);
    expect(calls.some(c => c.path.startsWith('/lots?'))).toBe(false);
  });
  it('blocks an allowed update when selected lot metadata is missing rather than inventing origin or capacity', async () => {
    const missing = { ...original, editor_lots: [[]] }; const calls = mockHttp(); const { user } = formSetup({ stored: missing, action: 'update', editor: editorFromDetail(missing, session) });
    await user.type(screen.getByLabelText('Alasan koreksi'), 'Tidak ada seed'); expect(screen.getByRole('button', { name: 'Simpan Perubahan' })).toBeDisabled();
    expect(screen.getByText(/Rincian lot untuk koreksi belum tersedia/)).toBeInTheDocument(); expect(calls.some(c => c.path === '/preview')).toBe(false);
  });
  it.each(['update', 'delete'] as const)('enforces server action denial for a direct %s form', async action => {
    const blocked: Schema['Detail'] = { ...original, actions: { ...original.actions, [action]: { allowed: false, reason: 'Periode sudah ditutup.' } } };
    const calls = mockHttp(); formSetup({ stored: blocked, action, editor: editorFromDetail(blocked, session) });
    expect(screen.getByRole('alert')).toHaveTextContent('Periode sudah ditutup.'); expect(screen.getByRole('button', { name: action === 'delete' ? 'Hapus Konversi' : 'Simpan Perubahan' })).toBeDisabled();
    expect(calls.some(c => c.path === '/preview' || c.path === '/apply')).toBe(false);
  });
  it('previews and deletes with null input, showing the server reversal independently from original and new journals', async () => {
    const calls = mockHttp(); const { user, applied } = formSetup({ stored: original, action: 'delete' });
    expect(screen.queryByLabelText('Hasil utama aktual (kg)')).not.toBeInTheDocument();
    await user.type(screen.getByLabelText('Alasan hapus'), 'Salah pencatatan QA'); await waitFor(() => expect(screen.getByRole('button', { name: 'Hapus Konversi' })).toBeEnabled());
    expect(screen.getByRole('region', { name: 'Rencana pembalik dari server' })).toHaveTextContent('Hasil dibalik');
    expect(screen.getByRole('region', { name: 'Jurnal asal (tetap tercatat)' })).toHaveTextContent('Persediaan hasil');
    expect(screen.getByRole('heading', { name: 'Stok yang akan dibalik' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Hapus Konversi' })); await waitFor(() => expect(applied).toHaveBeenCalledOnce());
    const sent = calls.find(c => c.path === '/apply')!.body!; expect(sent.input).toBeNull(); expect(sent.action).toBe('delete'); expect(sent.document_id).toBe(original.summary.document_id); expect(sent.revision).toBe(1);
    expect(sent.reason).toBe('Salah pencatatan QA'); expect(pending(session)).toBeNull();
  });
  it('keeps an uncertain deletion for exact recovery without automatic replay', async () => {
    const calls = mockHttp(r => r.path === '/apply' ? Promise.reject(new Error('lost')) : undefined);
    const { user, uncertain } = formSetup({ stored: original, action: 'delete' }); await user.type(screen.getByLabelText('Alasan hapus'), 'QA hasil belum pasti');
    await waitFor(() => expect(screen.getByRole('button', { name: 'Hapus Konversi' })).toBeEnabled()); await user.click(screen.getByRole('button', { name: 'Hapus Konversi' })); await waitFor(() => expect(uncertain).toHaveBeenCalledOnce());
    const saved = pending(session) as Pending; expect(saved.command.input).toBeNull(); expect(saved.command.action).toBe('delete'); expect(saved.original?.summary.document_id).toBe(original.summary.document_id); expect(saved.editor).toBeUndefined();
    expect(calls.filter(c => c.path === '/apply')).toHaveLength(1);
  });
  it('opens Ubah/Hapus only from allowed server detail actions and can navigate directly to Ubah', async () => {
    const calls = mockHttp(); const { user } = setup(<LotConversionApplication parent={session} />, '/dokumen/' + original.summary.document_id);
    await screen.findByRole('link', { name: 'Ubah' }); expect(screen.getByRole('link', { name: 'Hapus' })).toBeInTheDocument();
    await user.click(screen.getByRole('link', { name: 'Ubah' })); await screen.findByRole('heading', { name: 'Ubah konversi produk' });
    expect(screen.getByRole('textbox', { name: 'Jumlah dari lot LOT-QA (kg)' })).toHaveValue('10'); expect(calls.some(c => c.path === '/apply')).toBe(false);
  });
});

describe('Referensi opsional dan hasil samping formula (HTTP mock)', () => {
  it('accepts an empty reference and preserves whitespace as typed rather than silently rewriting it', async () => {
    const calls = mockHttp(); const { user } = formSetup(); await ready();
    await user.clear(screen.getByLabelText('Referensi')); await ready();
    expect(calls.filter(c => c.path === '/preview').at(-1)?.body?.input?.reference).toBe('');
    await user.type(screen.getByLabelText('Referensi'), '  QA  '); await ready();
    expect(calls.filter(c => c.path === '/preview').at(-1)?.body?.input?.reference).toBe('  QA  ');
  });
  it('prefills every formula byproduct identity but does not fabricate actual yield or a zero book value', async () => {
    const withSides: Schema['Formula'] = { ...formula, byproducts: [{ product: { value: id(30), label: 'Bekatul sumber' }, unit: 'kg', quantity: '1.5', base_unit: 'kg', ratio_source: '1', ratio_base: '1' }, { product: { value: id(31), label: 'Sekam sumber' }, unit: 'kg', quantity: null, base_unit: 'kg', ratio_source: '1', ratio_base: '1' }] };
    const calls = mockHttp(r => r.path.startsWith('/formulas/') ? response(withSides) : r.path.startsWith('/formulas?') ? response({ items: [product], pagination: { page: 1, per_page: 20, total: 1, more: false } }) : undefined);
    const { user } = formSetup({ draft: undefined }); await user.click(screen.getByRole('combobox', { name: 'Produk dan formula' })); await user.click(await screen.findByRole('option', { name: product.label }));
    await screen.findByRole('combobox', { name: 'Produk hasil samping 2' }); expect(screen.getByRole('combobox', { name: 'Produk hasil samping 1' })).toHaveValue('Bekatul sumber'); expect(screen.getByRole('combobox', { name: 'Produk hasil samping 2' })).toHaveValue('Sekam sumber');
    expect(screen.getByLabelText('Jumlah hasil samping 1')).toHaveValue(''); expect(screen.getByLabelText('Jumlah hasil samping 2')).toHaveValue(''); expect(screen.getByLabelText('Nilai pembukuan hasil samping 1 (Rp)')).toHaveValue('');
    expect(screen.getByRole('button', { name: 'Hapus hasil samping 1' })).toBeDisabled(); expect(screen.getByRole('combobox', { name: 'Produk hasil samping 1' })).toBeDisabled();
    expect(calls.some(c => c.path === '/preview' || c.path === '/apply')).toBe(false);
  });
});

describe('Navigasi dan penolakan aman (HTTP mock)', () => {
  it('appends bounded mobile pages without duplicate rows or repeated month headings', async () => {
    vi.stubGlobal('matchMedia', vi.fn(() => ({ matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn() })));
    const second = { ...original.summary, document_id: id(91), number: 'KV-QA-DUA', detail_path: '/manufaktur/konversi/dokumen/' + id(91) }, november = { ...original.summary, document_id: id(92), number: 'KV-QA-TIGA', date: '2026-11-30', detail_path: '/manufaktur/konversi/dokumen/' + id(92) };
    const calls = mockHttp(r => r.path.startsWith('/documents?') ? response(new URLSearchParams(r.path.split('?')[1]).get('page') === '1' ? { items: [original.summary, second], pagination: { page: 1, per_page: 20, more: true, total: 3 } } : { items: [second, november], pagination: { page: 2, per_page: 20, more: false, total: 3 } }) : undefined);
    const { user } = setup(<LotConversionApplication parent={session} />, '/'); await screen.findByRole('link', { name: /KV-QA-DUA/ });
    await user.click(screen.getByRole('button', { name: 'Muat berikutnya' })); await screen.findByRole('link', { name: /KV-QA-TIGA/ });
    expect(screen.getAllByRole('link', { name: /KV-QA-/ })).toHaveLength(3); expect(screen.getAllByRole('heading', { name: 'Desember 2026' })).toHaveLength(1); expect(screen.getAllByRole('heading', { name: 'November 2026' })).toHaveLength(1);
    expect(calls.some(c => c.path.includes('page=2') && c.path.includes('per_page=20'))).toBe(true);
  });
  it('rejects malformed bootstrap with a readable error before any catalogue or write access', async () => {
    const calls = mockHttp(r => r.path === '/bootstrap' ? response({ api_version: '1', company_id: id(99) }) : undefined);
    setup(<LotConversionApplication parent={session} />, '/');
    expect(await screen.findByRole('alert')).toHaveTextContent('Respons akses konversi belum sesuai.');
    expect(calls.every(c => c.path === '/bootstrap')).toBe(true);
  });
  it('holds malformed recovery status without an automatic replay', async () => {
    const calls = mockHttp(r => r.path.startsWith('/requests/') ? response('invalid status') : undefined);
    const resolved = vi.fn(); setup(<LotConversionRecovery session={session} value={draft} resolved={resolved} cancelled={vi.fn()} access={vi.fn()} />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Respons status belum dapat diverifikasi.');
    expect(resolved).not.toHaveBeenCalled(); expect(calls.some(c => c.path === '/apply' || c.path === '/cancel')).toBe(false);
  });
  it('uses the server legacy detail link and keeps new detail/filter navigation in the isolated app', async () => {
    const old = { ...original.summary, document_id: id(90), number: 'KV-QA-LAMA', detail_path: '/manufaktur/konversi/' + id(90) };
    const calls = mockHttp(r => r.path.startsWith('/documents?') ? response({ items: [original.summary, old], pagination: { page: 1, per_page: 20, more: false, total: 2 } }) : undefined);
    const { user, router } = setup(<LotConversionApplication parent={session} />, '/?q=QA&per_page=50');
    const oldLink = await screen.findByRole('link', { name: /KV-QA-LAMA/ }); expect(oldLink).toHaveAttribute('href', old.detail_path);
    await user.click(screen.getByRole('link', { name: /KV-QA-ASAL/ })); await screen.findByRole('link', { name: 'Ubah' });
    await user.click(screen.getByRole('button', { name: '← Kembali' })); await screen.findByRole('link', { name: /KV-QA-ASAL/ });
    expect(router.state.location.search).toContain('q=QA'); expect(screen.getByRole('combobox', { name: 'Jumlah per halaman' })).toHaveValue('50');
    expect(calls.some(c => c.path === '/apply')).toBe(false);
  });
  it('keeps a read-only actor from preview/apply and hides write actions on detail', async () => {
    const readOnly = { ...session, capabilities: { read: true, write: false } };
    const calls = mockHttp(); formSetup({ session: readOnly });
    expect(screen.getByRole('button', { name: 'Simpan Konversi' })).toBeDisabled(); expect(screen.getByText('Akun ini hanya memiliki akses baca.')).toBeInTheDocument();
    expect(calls.some(c => c.path === '/preview' || c.path === '/apply')).toBe(false);
  });
  it('preserves a stale restored update while holding Simpan against a newer server document revision', async () => {
    const saved: Pending = { ...draft, command: { ...exact, action: 'update', revision: 1, reason: 'Isian lama', input: { ...input, reference: 'Usulan operator lama' } }, display: { ...draft.display, reference: 'Usulan operator lama' }, original };
    const newer = { ...original, summary: { ...original.summary, revision: 2 } };
    const calls = mockHttp(); formSetup({ stored: newer, action: 'update', editor: editorFromDetail(newer, session), draft: saved });
    expect(screen.getByLabelText('Referensi')).toHaveValue('Usulan operator lama'); expect(screen.getByText(/Isian pemulihan berasal dari versi dokumen sebelumnya/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Simpan Perubahan' })).toBeDisabled(); expect(calls.some(c => c.path === '/preview' || c.path === '/apply')).toBe(false);
  });
});

describe('Dated stock readiness delta through the form', () => {
  const availability = (path: string, qty: string) => { const p = new URLSearchParams(path.split('?')[1]); return { context: { company_id: session.company_id, warehouse_id: p.get('warehouse_id'), date: p.get('date'), manufactured_product_id: p.get('manufactured_product_id'), formula_revision: Number(p.get('formula_revision')) }, checked_at: '2026-12-09T00:00:00Z', fingerprint: 'd'.repeat(64), materials: formula.materials.map((m, i) => ({ ordinal: i + 1, product_id: m.product.value, unit: m.unit, base_unit: m.base_unit, ratio_source: m.ratio_source, ratio_base: m.ratio_base, available_quantity_base: qty, state: 'ready', reason: null })) }; };
  it('ignores an old date response arriving after the new date and invalidates old lot selections', async () => {
    const reads: { path: string; finish: (r: Response) => void }[] = [];
    const calls = mockHttp(r => r.path.startsWith('/availability?') ? new Promise<Response>(finish => reads.push({ path: r.path, finish })) : undefined);
    const { container } = formSetup(); await waitFor(() => expect(reads).toHaveLength(1));
    fireEvent.change(screen.getByLabelText('Tanggal konversi'), { target: { value: '2026-12-08' } }); await waitFor(() => expect(reads).toHaveLength(2));
    await act(async () => reads[1].finish(response(availability(reads[1].path, '0'))));
    const summary = container.querySelector('.conversion-stock-readiness')!;
    await waitFor(() => expect(within(summary as HTMLElement).getByText('0 kg')).toBeInTheDocument());
    await act(async () => reads[0].finish(response(availability(reads[0].path, '99999'))));
    expect(within(summary as HTMLElement).queryByText('99.999 kg')).not.toBeInTheDocument();
    expect(screen.getByLabelText('Referensi')).toHaveValue(input.reference);
    expect(screen.getByRole('textbox', { name: 'Jumlah dari lot LOT-QA (kg)' })).toHaveValue('10');
    expect(screen.getByRole('button', { name: 'Simpan Konversi' })).toBeDisabled(); expect(calls.filter(r => r.path === '/apply')).toHaveLength(0);
  });
  it('failed stock read stays unknown, keeps all input, and Batal sends no business write', async () => {
    const calls = mockHttp(r => r.path.startsWith('/availability?') ? response({ code: 'unavailable', message: 'Stok belum dapat diperiksa.', fields: [], request_id: null }, 503) : undefined);
    const { user, container, cancelled } = formSetup(); await screen.findByText(/Stok belum dapat diperiksa/);
    const summary = container.querySelector('.conversion-stock-readiness')!;
    expect(within(summary as HTMLElement).queryByText('0 kg')).not.toBeInTheDocument(); expect(within(summary as HTMLElement).getByRole('button', { name: 'Coba lagi' })).toBeEnabled();
    expect(screen.getByLabelText('Jumlah bahan 1 (kg)')).toHaveValue('10');
    await user.click(screen.getByRole('button', { name: 'Batal' })); expect(cancelled).toHaveBeenCalledOnce(); expect(calls.filter(r => r.path === '/apply')).toHaveLength(0);
  });
});
