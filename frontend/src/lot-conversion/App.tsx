import {PageTitle} from '../components/PageTitle';
import {LoadingStatus} from '../components/LoadingStatus';
import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useInfiniteQuery, useQuery, useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { useDocumentGuard } from '../components/useDocumentGuard';
import { SearchSelect, ChoiceAccessChanged, type Choice, type LoadChoices } from '../components/SearchSelect';
import { useAppendObserver, useMobileList } from '../components/PagedTransactions';
import { rupiah } from '../components/money';
import { LotAllocationEditor, allocationValidity, lotContextKey, type LotAllocation, type LotLoader } from './LotAllocationEditor';
import { CostImpact, type CostImpactData } from './CostImpact';
import { quantityFromMicros, quantityMicros } from './quantity';
import { ApiError, accessChanged, call, date, forget, matchApplied, moneyInput, moneyMinor, pending, readBootstrap, remember, scope, unknownWrite, validCommand, validCompanyHint, validMinor, validQuantity, validSession, type Command, type EditorSnapshot, type InvalidPending, type Pending, type Schema, type Session } from './api';
import '../receiving/receiving.scss';
import './application.scss';
import { StockReadiness } from './StockReadiness';
import { hasShellHeading, useShellHeading } from './useShellHeading';
import { availabilityKey, availabilityParams, matchesAvailability, sharedUsage, toBase, type Availability, type AvailabilityContext } from './availability';

const prefix = (s: Session) => ['lot-conversions', ...scope(s)];
const BASE = '/manufaktur/konversi';
const sessionKey = (s: Session) => JSON.stringify(scope(s));
function listReturn(value: unknown): string {
  if (typeof value !== 'string' || value.length > 1400) return '/';
  try { const url = new URL(value, 'https://return.invalid'); if (url.origin === 'https://return.invalid' && url.pathname === '/' && [...url.searchParams.keys()].every(k => ['q', 'page', 'per_page'].includes(k))) return url.pathname + url.search; } catch { /* untrusted navigation state */ }
  return '/';
}
type MaterialRow = { id: string; formula: Schema['FormulaMaterial']; quantity: string; allocations: LotAllocation[] };
type ProcessRow = { id: string; account: Choice | null; amount: string };
type SideRow = { id: string; product: Choice | null; unit: string; quantity: string; book: string; operational: string };
type Values = { date: string; reference: string; output: string; bookBasis: string; operationalBasis: string; reason: string };
type RatioSnapshot = { base_unit: string; ratio_source: string; ratio_base: string };
function ratioSnapshot(value: Schema['FormulaMaterial']): RatioSnapshot | null {
  const v = value as Schema['FormulaMaterial'] & Partial<RatioSnapshot>;
  return typeof v.base_unit === 'string' && validQuantity(v.ratio_source, true) && validQuantity(v.ratio_base, true)
    ? { base_unit: v.base_unit, ratio_source: v.ratio_source, ratio_base: v.ratio_base } : null;
}
/** Quantity conversion only. Remainders are rejected instead of rounded. */
export const baseQuantity = toBase;

function State({ error, retry }: { error?: unknown; retry?: () => void }) {
  if(!error)return <LoadingStatus/>;return <section className="receiving-section"><p role={error ? 'alert' : 'status'}>{error instanceof Error ? error.message : 'Data belum dapat dimuat.'}</p>{!!error && retry && <button className="btn btn-outline-secondary" type="button" onClick={retry}>Coba lagi</button>}</section>;
}
function fieldLabel(field: string): string {
  const material = field.match(/^input\.materials\.(\d+)/), side = field.match(/^input\.byproducts\.(\d+)/), process = field.match(/^input\.process_costs\.(\d+)/);
  return material ? `Bahan ${Number(material[1]) + 1}` : side ? `Hasil samping ${Number(side[1]) + 1}` : process ? `Biaya proses ${Number(process[1]) + 1}` : field === 'input.date' ? 'Tanggal' : field.includes('allocation') ? 'Dasar alokasi hasil' : field.includes('output') ? 'Hasil utama' : 'Konversi';
}
function Errors({ fields }: { fields: { field: string; message: string }[] }) {
  return fields.length ? <ul className="receiving-error" aria-label="Rincian kesalahan">{fields.map((field, i) => <li key={field.field + ':' + i}><strong>{fieldLabel(field.field)}:</strong> {field.message}</li>)}</ul> : null;
}
function JournalRows({ rows, title }: { rows: Schema['JournalLine'][]; title: string }) {
  if (!rows.length) return null;
  return <section className="lot-conversion receiving-section"><div className="lot-journal-wrap" role="region" tabIndex={0} aria-label={title}><table><caption>{title}</caption><thead><tr><th scope="col">Akun</th><th scope="col">Debit</th><th scope="col">Kredit</th></tr></thead><tbody>{rows.map((row, i) => <tr key={row.account + ':' + i}><th scope="row">{row.label || row.account}</th><td>{rupiah(row.debit_minor)}</td><td>{rupiah(row.credit_minor)}</td></tr>)}</tbody></table></div></section>;
}
/** Rehydrate only the canonical correction-aware Lot metadata. No balance or
 * provenance is reconstructed from historical preview amounts. */
export function editorFromDetail(detail: Schema['Detail'], session: Session): EditorSnapshot | undefined {
  if (!Array.isArray(detail.editor_lots) || detail.editor_lots.length !== detail.input.materials.length || detail.preview.materials.length !== detail.input.materials.length) return undefined;
  for (let i = 0; i < detail.input.materials.length; i++) {
    const material = detail.input.materials[i], sources = detail.editor_lots[i], snapshot = detail.preview.materials[i];
    if (!Array.isArray(sources) || sources.length !== material.lots.length || snapshot.product.value !== material.product_id || sources.some((lot, j) => lot.lot_id !== material.lots[j].lot_id || lot.product.value !== material.product_id || lot.warehouse.value !== detail.input.warehouse_id)) return undefined;
  }
  return { warehouse: detail.summary.warehouse, formula: { product: detail.summary.product, revision: detail.input.formula_revision, output: detail.input.output, materials: detail.preview.materials.map(m => ({ product: m.product, unit: m.unit, quantity: m.quantity, base_unit: m.base_unit, ratio_source: m.ratio_source, ratio_base: m.ratio_base })), byproducts: [] }, lots: detail.editor_lots.map((lots, i) => lots.map(lot => ({ ...lot, context_key: lotContextKey({ actor_id: session.actor_id, company_id: session.company_id, product_id: detail.input.materials[i].product_id, warehouse_id: detail.input.warehouse_id }) }))) };
}
/** Totals and output allocations are server fields, never browser costing. */
export function costImpactView(p: Schema['Preview']): CostImpactData | null {
  if (!validMinor(p.book_total_minor) || p.difference_minor !== null && (typeof p.difference_minor !== 'string' || !/^-?[0-9]{1,15}$/.test(p.difference_minor))) return null;
  return { book_method: p.policy.method, book_total_minor: p.book_total_minor, operational_total_minor: p.operational_cost_minor,
    difference_minor: p.difference_minor,
    outputs: p.outputs.map((o, i) => ({ id: o.product.value + ':' + i, label: o.product.label, quantity_base: o.quantity_base, base_unit: o.base_unit, book_total_minor: o.book_value_minor, operational_total_minor: o.operational_cost_minor })),
    journal_rows: p.journal.map((row, i) => ({ id: row.account + ':' + i, account: row.label || row.account, debit_minor: row.debit_minor, credit_minor: row.credit_minor })) };
}
function previewMatches(value: Schema['Preview'], c: Command, original?: Schema['Input']): boolean {
  const input = c.input ?? original;
  return !!input && !!value && value.action === c.action && value.date === input.date && value.warehouse?.value === input.warehouse_id
    && typeof value.fingerprint === 'string' && /^[0-9a-f]{64}$/.test(value.fingerprint) && ['FIFO', 'AVERAGE'].includes(value.policy?.method)
    && Array.isArray(value.blockers) && Array.isArray(value.materials) && value.materials.length === input.materials.length
    && value.materials.every((m, i) => m.product?.value === input.materials[i].product_id && m.unit === input.materials[i].unit && quantityMicros(m.quantity) === quantityMicros(input.materials[i].quantity))
    && Array.isArray(value.outputs) && value.outputs.some(o => o.product?.value === input.manufactured_product_id)
    && Array.isArray(value.journal) && validMinor(value.material_book_value_minor) && validMinor(value.process_cost_minor)
    && (value.operational_cost_minor === null || validMinor(value.operational_cost_minor)) && costImpactView(value) !== null;
}

export type LotConversionFormProps = {
  session: Session; draft?: Pending; contextHeld?: boolean; stored?: Schema['Detail']; action?: 'update' | 'delete'; editor?: EditorSnapshot;
  onCancel: () => void; onApplied: (value: Schema['Applied']) => void;
  onUncertain: (value: Pending) => void; onAccessLost: () => void;
};
export function LotConversionForm({ session, draft, contextHeld = false, stored, action, editor, onCancel, onApplied, onUncertain, onAccessLost }: LotConversionFormProps) {
  const editing = !!action, deleting = action === 'delete';
  const restored = draft && draft.command.action === (action ?? 'create') && (!stored || draft.document_id === stored.summary.document_id) ? draft : undefined;
  const staleDraft = !!restored && !!stored && restored.command.revision !== stored.summary.revision;
  const input = restored?.command.input ?? stored?.input;
  const initialEditor = deleting ? undefined : restored?.editor ?? editor;
  const actionBlocked = !!action && (!stored || !stored.actions[action].allowed);
  const missingEditor = !!stored && !initialEditor && !deleting;
  const initialScope = useRef(sessionKey(session));
  const changedContext = initialScope.current !== sessionKey(session) || contextHeld;
  const [warehouse, setWarehouse] = useState<Choice | null>(initialEditor?.warehouse ?? null);
  const [formulaChoice, setFormulaChoice] = useState<Choice | null>(initialEditor?.formula.product ?? null);
  const [formula, setFormula] = useState<Schema['Formula'] | null>(initialEditor?.formula ?? null);
  const [rows, setRows] = useState<MaterialRow[]>(() => input && initialEditor ? input.materials.map((m, i) => ({ id: crypto.randomUUID(), formula: initialEditor.formula.materials[i], quantity: m.quantity, allocations: m.lots.map((l, j) => ({ ...l, revision: restored ? l.revision : initialEditor.lots[i][j].revision, source: initialEditor.lots[i][j] })) })) : []);
  const [process, setProcess] = useState<ProcessRow[]>(() => input?.process_costs.map(p => ({ id: crypto.randomUUID(), account: { value: p.account, label: p.account }, amount: moneyInput(p.amount_minor) })) ?? []);
  const [sides, setSides] = useState<SideRow[]>(() => input?.byproducts.map(b => ({ id: crypto.randomUUID(), product: { value: b.product_id, label: b.product_id }, unit: b.unit, quantity: b.quantity, book: moneyInput(b.book_value_minor), operational: input.operational_allocation?.side_values.find(v => v.product_id === b.product_id)?.amount_minor !== undefined ? moneyInput(input.operational_allocation.side_values.find(v => v.product_id === b.product_id)!.amount_minor) : '' })) ?? []);
  const [allocateOperational, setAllocateOperational] = useState(!!input?.operational_allocation);
  const fixedSideIds = new Set(editing ? stored?.input.byproducts.map(b => b.product_id) ?? [] : formula?.byproducts?.map(b => b.product.value) ?? []);
  const form = useForm<Values>({ mode: 'onChange', defaultValues: { date: input?.date ?? session.today, reference: input?.reference ?? '', output: input?.output.quantity ?? '', bookBasis: input?.book_allocation_basis ?? '', operationalBasis: input?.operational_allocation?.basis ?? '', reason: restored?.command.reason ?? '' } });
  const values = form.watch();
  const [ids] = useState(() => ({ request_id: crypto.randomUUID(), event_id: crypto.randomUUID(), document_id: stored?.summary.document_id ?? crypto.randomUUID() }));
  const [dirtyChoices, setDirtyChoices] = useState(false), [busy, setBusy] = useState(false), [uncertain, setUncertain] = useState(false), [accessHold, setAccessHold] = useState(false);
  const [error, setError] = useState(''), [fields, setFields] = useState<{ field: string; message: string }[]>([]);
  const [preview, setPreview] = useState<{ key: string; value: Schema['Preview'] } | null>(null), [checking, setChecking] = useState(false), [attempt, setAttempt] = useState(0);
  const [previewError, setPreviewError] = useState('');
  const lock = useRef(false), completed = useRef(false);
  const initialDocument = useRef(stored ? { id: stored.summary.document_id, revision: stored.summary.revision } : null);
  const changedDocument = !!stored && !!initialDocument.current && (stored.summary.document_id !== initialDocument.current.id || stored.summary.revision !== initialDocument.current.revision);
  const held = busy || uncertain || accessHold || changedContext || changedDocument || staleDraft;
  const lost = useCallback(() => { setAccessHold(true); onAccessLost(); }, [onAccessLost]);
  const dirty = form.formState.isDirty || dirtyChoices;
  const guard = useDocumentGuard(dirty, busy, uncertain);

  const loadChoice = useCallback((kind: 'warehouses' | 'formulas' | 'products' | 'accounts'): LoadChoices => async (q, page, signal) => {
    try { const result = await call<Schema['ChoicePage']>('/' + kind + '?' + new URLSearchParams({ q, page: String(page), per_page: '20' }), session, signal); return { items: result.items, page: result.pagination.page, more: result.pagination.more }; }
    catch (e) { if (accessChanged(e)) { lost(); throw new ChoiceAccessChanged(); } throw e; }
  }, [session.actor_id, session.company_id, lost]);
  const lotLoad: LotLoader = useCallback(async (q, page, signal, context) => {
    if (context.actor_id !== session.actor_id || context.company_id !== session.company_id) throw new ChoiceAccessChanged();
    try { const params = new URLSearchParams({ q, page: String(page), per_page: '20', warehouse_id: context.warehouse_id, product_id: context.product_id }); if (editing && stored) params.set('document_revision', String(stored.summary.revision)); if (!editing) { if (!context.date || !formula) throw new Error('Pilih tanggal dan formula sebelum memilih lot.'); params.set('date', context.date); params.set('manufactured_product_id', formula.product.value); params.set('formula_revision', String(formula.revision)); } const path = editing && stored ? '/documents/' + stored.summary.document_id + '/lots' : '/available-lots'; const result = await call<Schema['LotPage']>(path + '?' + params, session, signal); return { items: result.items, page: result.pagination.page, more: result.pagination.more }; }
    catch (e) { if (accessChanged(e)) { lost(); throw new ChoiceAccessChanged(); } throw e; }
  }, [session.actor_id, session.company_id, lost, editing, stored?.summary.document_id, stored?.summary.revision, formula?.product.value, formula?.revision]);
  const selectedFormula = useQuery({ queryKey: [...prefix(session), 'formula', formulaChoice?.value], queryFn: ({ signal }) => call<Schema['Formula']>('/formulas/' + encodeURIComponent(formulaChoice!.value), session, signal), enabled: !!formulaChoice && !held && !editing, retry: false });
  useEffect(() => { if (accessChanged(selectedFormula.error)) lost(); }, [selectedFormula.error, lost]);
  const staleFormula = !formula || !formulaChoice || formula.product.value !== formulaChoice.value || !editing && selectedFormula.data && selectedFormula.data.revision !== formula.revision;
  useEffect(() => {
    const first = selectedFormula.data;
    if (formula || !first || first.product.value !== formulaChoice?.value || !Array.isArray(first.materials) || first.materials.length < 1 || first.materials.length > 20 || held) return;
    setFormula(first); setRows(first.materials.map(m => ({ id: crypto.randomUUID(), formula: m, quantity: m.quantity ?? '', allocations: [] })));
    setSides(previous => [...first.byproducts.map(b => previous.find(row => row.product?.value === b.product.value) ?? { id: crypto.randomUUID(), product: b.product, unit: b.unit, quantity: '', book: '', operational: '' }), ...previous.filter(row => !first.byproducts.some(b => b.product.value === row.product?.value))]);
    if (!form.getValues('output') && first.output.quantity !== null) form.setValue('output', first.output.quantity, { shouldDirty: true });
  }, [selectedFormula.data, formulaChoice?.value, formula, held]);
  const applyFormula = () => {
    const next = selectedFormula.data;
    if (!next || held || next.product.value !== formulaChoice?.value || !Array.isArray(next.materials) || next.materials.length < 1 || next.materials.length > 20) return;
    if (formula && rows.length && !window.confirm('Gunakan formula ini dan ganti baris bahan serta hasil samping sebelumnya? Tanggal, referensi, dan biaya proses tetap.')) return;
    setFormula(next); setRows(next.materials.map(m => ({ id: crypto.randomUUID(), formula: m, quantity: m.quantity ?? '', allocations: [] }))); setSides(next.byproducts.map(b => ({ id: crypto.randomUUID(), product: b.product, unit: b.unit, quantity: '', book: '', operational: '' }))); setDirtyChoices(true);
    if (!form.getValues('output') && next.output.quantity !== null) form.setValue('output', next.output.quantity, { shouldDirty: true });
  };
  const stockContext: AvailabilityContext | null = !editing && !held && !staleFormula && warehouse && formula && /^\d{4}-\d{2}-\d{2}$/.test(values.date) && values.date <= session.today
    ? { company_id: session.company_id, warehouse_id: warehouse.value, date: values.date, manufactured_product_id: formula.product.value, formula_revision: formula.revision } : null;
  const stockKey = stockContext ? availabilityKey(stockContext) : null;
  const stock = useQuery({ queryKey: [...prefix(session), 'availability', stockKey], enabled: !!stockContext, retry: false, refetchOnWindowFocus: false,
    queryFn: async ({ signal }) => {
      const context = stockContext!, materialSnapshot = formula!.materials;
      const value = await call<Availability>('/availability?' + availabilityParams(context), session, signal);
      if (signal.aborted) throw new DOMException('Permintaan dibatalkan', 'AbortError');
      if (!matchesAvailability(value, context, materialSnapshot)) throw new Error('Respons stok atau satuan tidak sesuai isian. Pilih kembali formula terbaru sebelum melanjutkan.');
      return value;
    } });
  useEffect(() => { if (accessChanged(stock.error)) lost(); }, [stock.error, lost]);
  const currentStock = stockContext && stock.data && matchesAvailability(stock.data, stockContext, formula!.materials) ? stock.data : undefined;
  const usage = sharedUsage(rows);
  const refreshStock = () => { setPreview(null); setAttempt(n => n + 1); void stock.refetch(); };
  const command = useMemo<Command | null>(() => {
    if (held || completed.current || !session.capabilities.write || actionBlocked || missingEditor || editing && !values.reason.trim() || restored && stored && restored.command.revision !== stored.summary.revision) return null;
    if (deleting) return { ...ids, company_id: session.company_id, action: 'delete', revision: stored!.summary.revision, reason: values.reason.trim(), fingerprint: null, input: null };
    if (!warehouse || staleFormula || !formula || !validQuantity(values.output, true) || !values.date || values.date > session.today || editing && values.date !== stored!.input.date) return null;
    const materials: Schema['Material'][] = [];
    for (const row of rows) {
      const ratio = ratioSnapshot(row.formula), required = baseQuantity(row.quantity, ratio);
      if (required === null || !ratio) return null;
      if (quantityMicros(required) === 0n) { if (row.allocations.length) return null; }
      else if (!allocationValidity(row.allocations, lotContextKey({ actor_id: session.actor_id, company_id: session.company_id, product_id: row.formula.product.value, warehouse_id: warehouse.value, ...(!editing ? { date: values.date } : {}) }), required, ratio.base_unit).valid) return null;
      materials.push({ product_id: row.formula.product.value, unit: row.formula.unit, quantity: row.quantity, lots: row.allocations.map(({ lot_id, revision, quantity_base }) => ({ lot_id, revision, quantity_base })) });
    }
    const process_costs: Schema['ProcessCost'][] = [];
    for (const row of process) { const amount_minor = moneyMinor(row.amount); if (!row.account || amount_minor === null) return null; process_costs.push({ account: row.account.value, amount_minor }); }
    const byproducts: Schema['Byproduct'][] = [], side_values: Schema['SideValue'][] = [];
    if ([...fixedSideIds].some(id => !sides.some(row => row.product?.value === id))) return null;
    for (const row of sides) { const book_value_minor = moneyMinor(row.book), amount_minor = moneyMinor(row.operational); if (!row.product || !row.unit.trim() || !validQuantity(row.quantity) || book_value_minor === null || allocateOperational && amount_minor === null) return null; byproducts.push({ product_id: row.product.value, unit: row.unit.trim(), quantity: row.quantity, book_value_minor }); if (allocateOperational) side_values.push({ product_id: row.product.value, amount_minor: amount_minor! }); }
    const candidate: Command = { ...ids, company_id: session.company_id, action: action ?? 'create', revision: stored?.summary.revision ?? 0, reason: editing ? values.reason.trim() : '', fingerprint: null, input: { warehouse_id: warehouse.value, date: values.date, manufactured_product_id: formula.product.value, formula_revision: formula.revision, reference: values.reference, output: { quantity: values.output, unit: formula.output.unit }, materials, process_costs, byproducts, book_allocation_basis: values.bookBasis.trim(), operational_allocation: allocateOperational ? { basis: values.operationalBasis.trim(), side_values } : null } };
    return validCommand(candidate, session) ? candidate : null;
  }, [JSON.stringify(values), rows, process, sides, allocateOperational, warehouse, formula, staleFormula, held, session.actor_id, session.company_id, session.capabilities.write, session.today, ids, action, stored, actionBlocked, missingEditor]);
  const commandKey = JSON.stringify(command);
  useEffect(() => {
    setPreviewError(''); setFields([]);
    if (!command) { setChecking(false); return; }
    const abort = new AbortController(); setChecking(true);
    const timer = setTimeout(() => { void call<Schema['Preview']>('/preview', session, abort.signal, command).then(value => {
      if (abort.signal.aborted) return;
      if (!previewMatches(value, command, stored?.input)) throw new Error('Respons pratinjau tidak sesuai isian. Tidak ada penyimpanan. Muat ulang dampak sebelum melanjutkan.');
      setPreview({ key: commandKey, value });
    }).catch(e => { if (abort.signal.aborted) return; setPreviewError(e instanceof Error ? e.message : 'Dampak belum dapat dihitung.'); if (e instanceof ApiError) setFields(e.detail.fields); if (accessChanged(e)) lost(); }).finally(() => { if (!abort.signal.aborted) setChecking(false); }); }, 300);
    return () => { clearTimeout(timer); abort.abort(); };
  }, [commandKey, attempt]);
  const save = form.handleSubmit(async () => {
    if (lock.current || completed.current || held || checking || !command || !preview || preview.key !== commandKey || previewError || preview.value.blockers.length) return;
    const existing = pending(session);
    if (existing) { setUncertain(true); setError('Masih ada permintaan yang belum dipastikan. Pengiriman baru ditahan.'); if (!('invalid' in existing)) onUncertain(existing); return; }
    lock.current = true; setBusy(true); setError(''); setFields([]); let sent = false, saved: Pending | undefined;
    try {
      const exact = { ...command, fingerprint: preview.value.fingerprint };
      const editorSnapshot: EditorSnapshot | undefined = deleting ? undefined : { warehouse: { value: warehouse!.value, label: warehouse!.label }, formula: formula!, lots: rows.map(row => row.allocations.map(a => a.source)) };
      saved = remember(session, exact, { label: formula?.product.label ?? stored!.summary.product.label, date: (command.input ?? stored!.input).date, reference: (command.input ?? stored!.input).reference }, editorSnapshot, stored);
      sent = true; const response = await call<Schema['Applied']>('/apply', session, undefined, exact, true);
      if (!matchApplied(response, exact)) throw new Error('Bukti Simpan tidak cocok. Periksa permintaan yang sama sebelum melanjutkan.');
      completed.current = true; guard.release();
      if (!forget(session)) { setUncertain(true); setError('Transaksi sudah tercatat, tetapi catatan browser belum dapat dibersihkan. Jangan membuat pengganti.'); return; }
      onApplied(response);
    } catch (e) {
      if (sent && unknownWrite(e)) { setUncertain(true); setError(e instanceof Error ? e.message : 'Hasil Simpan belum pasti.'); onUncertain(saved!); }
      else {
        if (saved && !forget(session)) { setUncertain(true); setError('Catatan permintaan belum dapat dibersihkan. Periksa hasil sebelum membuat pengganti.'); onUncertain(saved); return; }
        if (accessChanged(e)) lost();
        setError(e instanceof Error ? e.message : 'Belum disimpan. Isian tetap.'); if (e instanceof ApiError) setFields(e.detail.fields); setPreview(null);
      }
    } finally { lock.current = false; setBusy(false); }
  });
  const updateRow = (id: string, patch: Partial<MaterialRow>) => { setRows(list => list.map(row => row.id === id ? { ...row, ...patch } : row)); setDirtyChoices(true); };
  const choose = (setter: (value: Choice | null) => void) => (value: Choice | null) => { setter(value); setDirtyChoices(true); };
  const impact = preview ? costImpactView(preview.value) : null;
  const currentPreview = preview?.key === commandKey && !checking && !!command;
  return <form className="receiving-section" onSubmit={save} aria-busy={busy}>
    <h2>{deleting ? 'Hapus konversi produk' : editing ? 'Ubah konversi produk' : 'Konversi produk berdasarkan lot'}</h2><p>{deleting ? 'Pembalikan menjaga dokumen dan jurnal asal. Stok dan nilai diperiksa kembali oleh server; tidak ada penghapusan histori.' : 'Bahan dan hasil aktual dicatat pada satu gudang. Nilai pembukuan mengikuti kebijakan perusahaan; biaya batch produksi ditampilkan terpisah.'}</p>
    {stored && <p className="receiving-hold">{stored.summary.number} · versi {stored.summary.revision} · tanggal asal {date(stored.input.date)}</p>}
    {actionBlocked && <p role="alert" className="receiving-error">{action && stored?.actions[action].reason || 'Tindakan tidak tersedia pada status dokumen ini.'}</p>}
    {missingEditor && <p role="alert" className="receiving-error">Rincian lot untuk koreksi belum tersedia dari server. Simpan ditahan; sumber dan jurnal tidak diubah.</p>}
    {changedDocument && <p role="alert" className="receiving-error">Versi dokumen berubah saat formulir terbuka. Isian tetap ditampilkan; Simpan ditahan. Buka kembali dokumen terbaru sebelum melanjutkan.</p>}
    {staleDraft && <p role="alert" className="receiving-error">Isian pemulihan berasal dari versi dokumen sebelumnya. Isian tetap terlihat; Simpan ditahan agar perubahan pengguna lain tidak tertimpa.</p>}
    {changedContext && <p role="alert" className="receiving-error">Perusahaan atau pengguna berubah. Isian tetap ditampilkan tetapi tidak dapat disimpan; buka kembali pada konteks yang benar.</p>}
    {accessHold && <p role="alert" className="receiving-error">Hak akses berubah. Isian tetap; buka kembali halaman sebelum melanjutkan.</p>}
    {!session.capabilities.write && <p role="status">Akun ini hanya memiliki akses baca.</p>}
    {error && <p role="alert" className="receiving-error">{error}</p>}<Errors fields={fields} />
    <fieldset disabled={held || !session.capabilities.write || actionBlocked} style={{ border: 0, padding: 0, minWidth: 0 }}>
      {!deleting && <><div className="field-grid"><SearchSelect label="Gudang" value={warehouse} onChange={choose(setWarehouse)} scope={sessionKey(session) + ':lot-warehouse'} load={loadChoice('warehouses')} required disabled={editing} onAccessChanged={lost} />
        <SearchSelect label="Produk dan formula" value={formulaChoice} onChange={choose(setFormulaChoice)} scope={sessionKey(session) + ':lot-formula'} load={loadChoice('formulas')} required disabled={editing} onAccessChanged={lost} /></div>
      {formulaChoice && !editing && <section aria-label="Versi formula"><p>{selectedFormula.isFetching ? 'Memuat versi formula…' : selectedFormula.data ? `Versi formula ${selectedFormula.data.revision}` : 'Versi formula belum tersedia.'}</p>{selectedFormula.isError && <State error={selectedFormula.error} retry={() => void selectedFormula.refetch()} />}{selectedFormula.data && staleFormula && <button type="button" className="btn btn-outline-primary" onClick={applyFormula}>Gunakan formula ini</button>}</section>}
      {formula && <p className="receiving-hold">Formula yang digunakan: {formula.product.label} · versi {formula.revision}{staleFormula ? '. Pilihan berubah; gunakan formula yang dipilih untuk melanjutkan. Isian sebelumnya tetap ditampilkan.' : ''}</p>}
      <div className="field-grid"><label>Tanggal konversi<input type="date" max={session.today} readOnly={editing} {...form.register('date', { required: true })} /></label><label>Referensi<input maxLength={240} {...form.register('reference', { maxLength: 240 })} /></label><label>Hasil utama aktual{formula ? ` (${formula.output.unit})` : ''}<input type="text" inputMode="decimal" autoComplete="off" {...form.register('output', { required: true, validate: value => validQuantity(value, true) })} aria-invalid={!!values.output && !validQuantity(values.output, true)} />{!!values.output && !validQuantity(values.output, true) && <span className="field-error">Isi jumlah positif, maksimal enam desimal tanpa pemisah ribuan.</span>}</label></div>
      <h3>Bahan aktual</h3>{!editing && stockContext && <button type="button" className="btn btn-link" disabled={stock.isFetching} onClick={refreshStock}>Periksa stok terbaru</button>}{!rows.length && <p role="status">Pilih dan gunakan formula untuk menampilkan bahan.</p>}
      {rows.map((row, index) => {
        const ratio = ratioSnapshot(row.formula), required = baseQuantity(row.quantity, ratio), zero = required !== null && quantityMicros(required) === 0n;
        return <section key={row.id} className="receiving-section"><h3>{index + 1}. {row.formula.product.label}</h3><label>Jumlah bahan {index + 1} ({row.formula.unit})<input type="text" inputMode="decimal" autoComplete="off" value={row.quantity} aria-invalid={required === null} onChange={event => updateRow(row.id, { quantity: event.target.value })} /></label>
          {ratio ? <p className="muted">Snapshot satuan: {ratio.ratio_source} {row.formula.unit} = {ratio.ratio_base} {ratio.base_unit}. Kebutuhan dasar: {required ?? 'Isian belum sah'} {ratio.base_unit}.</p> : <p role="alert">Snapshot satuan bahan belum tersedia dari server. Pratinjau dan Simpan ditahan; isian tidak diubah.</p>}
          {ratio && required === null && <p className="field-error">Jumlah atau konversi satuan belum sah, atau memerlukan lebih dari enam desimal. Tidak ada pembulatan diam-diam.</p>}
          {!editing && <StockReadiness day={values.date} selected={!!stockContext} material={currentStock?.materials[index]} used={usage.get(row.formula.product.value) ?? null} repeated={rows.filter(r => r.formula.product.value === row.formula.product.value).length > 1} pending={!!stockContext && stock.isFetching} error={stockContext && stock.isError ? (stock.error instanceof Error ? stock.error.message : 'Stok belum dapat diperiksa.') : undefined} retry={refreshStock} />}
          {zero && !row.allocations.length ? <p>Bahan nol tidak menggunakan lot.</p> : <LotAllocationEditor scope={{ actor_id: session.actor_id, company_id: session.company_id }} source={warehouse ? { product_id: row.formula.product.value, warehouse_id: warehouse.value, label: row.formula.product.label + ' · ' + warehouse.label, ...(!editing ? { date: values.date } : {}) } : null} requiredQuantityBase={required ?? ''} baseUnit={ratio?.base_unit ?? row.formula.unit} stock={editing ? undefined : { state: !stockContext ? 'unchecked' : stock.isFetching ? 'pending' : stock.isError ? 'error' : currentStock?.materials[index]?.state ?? 'unchecked', available_quantity_base: currentStock?.materials[index]?.available_quantity_base ?? null, used_quantity_base: usage.get(row.formula.product.value) ?? null, reason: currentStock?.materials[index]?.reason }} value={row.allocations} load={lotLoad} readScope={editing && stored ? 'correction:' + stored.summary.document_id + ':' + stored.summary.revision : 'create:' + values.date + ':' + (currentStock?.fingerprint ?? 'unchecked')} readOnly={held || !session.capabilities.write || !ratio} onChange={allocations => updateRow(row.id, { allocations })} />}
        </section>;
      })}
      <section className="receiving-section"><h3>Biaya proses</h3><p className="muted">Tambahan biaya proses memakai akun yang sah dan diperiksa pada pratinjau server. Harga atau biaya lot tidak dapat diubah dari formulir ini.</p>
        {process.map((row, i) => <div key={row.id} className="receiving-section"><SearchSelect label={'Akun biaya proses ' + (i + 1)} value={row.account} onChange={value => { setProcess(list => list.map(p => p.id === row.id ? { ...p, account: value } : p)); setDirtyChoices(true); }} scope={sessionKey(session) + ':lot-process-account:' + row.id} load={loadChoice('accounts')} required onAccessChanged={lost} /><label>Jumlah biaya proses {i + 1} (Rp)<input inputMode="decimal" value={row.amount} aria-invalid={moneyMinor(row.amount) === null} onChange={e => { setProcess(list => list.map(p => p.id === row.id ? { ...p, amount: e.target.value } : p)); setDirtyChoices(true); }} /></label>{moneyMinor(row.amount) === null && <span className="field-error">Isi nominal tanpa pemisah ribuan, maksimal dua desimal. Nol diperbolehkan.</span>}<button type="button" className="btn btn-outline-secondary" onClick={() => { setProcess(list => list.filter(p => p.id !== row.id)); setDirtyChoices(true); }}>Hapus biaya proses {i + 1}</button></div>)}
        <button type="button" className="btn btn-outline-secondary" disabled={process.length >= 20} onClick={() => { setProcess(list => [...list, { id: crypto.randomUUID(), account: null, amount: '' }]); setDirtyChoices(true); }}>Tambah biaya proses</button>
      </section>
      <section className="receiving-section"><h3>Hasil samping</h3><p className="muted">Nilai pembukuan hasil samping dan alokasi biaya batch produksi adalah dua dasar berbeda. Kosong pada biaya operasional berarti belum ditetapkan; nol berarti nilai nol yang diketahui.</p>
        {sides.map((row, i) => <div key={row.id} className="receiving-section"><SearchSelect label={'Produk hasil samping ' + (i + 1)} value={row.product} scope={sessionKey(session) + ':lot-side:' + row.id} load={loadChoice('products')} disabled={!!row.product && fixedSideIds.has(row.product.value)} required onAccessChanged={lost} onChange={value => { setSides(list => list.map(p => p.id === row.id ? { ...p, product: value } : p)); setDirtyChoices(true); }} /><div className="field-grid"><label>Satuan hasil samping {i + 1}<input maxLength={80} value={row.unit} onChange={e => { setSides(list => list.map(p => p.id === row.id ? { ...p, unit: e.target.value } : p)); setDirtyChoices(true); }} /></label><label>Jumlah hasil samping {i + 1}<input inputMode="decimal" value={row.quantity} aria-invalid={!validQuantity(row.quantity)} onChange={e => { setSides(list => list.map(p => p.id === row.id ? { ...p, quantity: e.target.value } : p)); setDirtyChoices(true); }} /></label><label>Nilai pembukuan hasil samping {i + 1} (Rp)<input inputMode="decimal" value={row.book} aria-invalid={moneyMinor(row.book) === null} onChange={e => { setSides(list => list.map(p => p.id === row.id ? { ...p, book: e.target.value } : p)); setDirtyChoices(true); }} /></label>{allocateOperational && <label>Biaya batch untuk hasil samping {i + 1} (Rp)<input inputMode="decimal" value={row.operational} aria-invalid={moneyMinor(row.operational) === null} onChange={e => { setSides(list => list.map(p => p.id === row.id ? { ...p, operational: e.target.value } : p)); setDirtyChoices(true); }} /></label>}</div><button type="button" className="btn btn-outline-secondary" disabled={!!row.product && fixedSideIds.has(row.product.value)} onClick={() => { setSides(list => list.filter(p => p.id !== row.id)); setDirtyChoices(true); }}>Hapus hasil samping {i + 1}</button></div>)}
        <button type="button" className="btn btn-outline-secondary" disabled={sides.length >= 20} onClick={() => { setSides(list => [...list, { id: crypto.randomUUID(), product: null, unit: '', quantity: '', book: '', operational: '' }]); setDirtyChoices(true); }}>Tambah hasil samping</button>
        {fixedSideIds.size > 0 && <p className="muted">Hasil samping dari formula tetap dicantumkan. Bila hasilnya tidak ada, isi jumlah dan nilai pembukuan nol secara eksplisit.</p>}{sides.length > 0 && <><label>Dasar nilai pembukuan hasil samping<textarea maxLength={480} {...form.register('bookBasis')} /></label><label className="check"><input type="checkbox" checked={allocateOperational} onChange={e => { setAllocateOperational(e.target.checked); setDirtyChoices(true); }} />Tetapkan alokasi biaya batch produksi per hasil</label>{allocateOperational ? <label>Dasar alokasi biaya batch produksi<textarea maxLength={480} {...form.register('operationalBasis')} /></label> : <p>Biaya batch per hasil belum ditetapkan. Nilai pembukuan tetap dihitung oleh server.</p>}</>}
      </section></>}
      {editing && <label>Alasan {deleting ? 'hapus' : 'koreksi'}<textarea maxLength={240} {...form.register('reason', { required: true, maxLength: 240 })} /></label>}
    </fieldset>
    <CostImpact data={impact} pending={checking || !!preview && !currentPreview} />
    {preview?.value.blockers.length ? <Errors fields={preview.value.blockers} /> : null}
    {previewError && <p role="alert" className="receiving-error">{previewError}</p>}
    {!command && !held && <p role="status">Lengkapi sumber, hasil, jumlah bahan dan pilihan lot yang sah untuk melihat dampak sebelum Simpan.</p>}
    {command && previewError && <button type="button" className="btn btn-outline-secondary" disabled={held || checking} onClick={() => setAttempt(n => n + 1)}>Hitung dampak lagi</button>}
    {stored && <JournalRows rows={stored.preview.journal} title="Jurnal asal (tetap tercatat)" />}
    {preview && <JournalRows rows={preview.value.reversal_journal} title="Rencana pembalik dari server" />}
    {preview && currentPreview && <section className="receiving-section" aria-label="Dampak stok dari server"><h3>{deleting ? 'Stok yang akan dibalik' : editing ? 'Stok pengganti dari server' : 'Dampak stok dari server'}</h3><p>{deleting ? 'Bahan dikembalikan dan hasil asal dikurangi melalui pembalik. Saldo berikut berasal dari server, tanpa perhitungan ulang di browser.' : editing ? 'Stok dokumen asal dibalik, kemudian bahan dan hasil pengganti dicatat secara atomik.' : 'Bahan digunakan dan hasil dicatat satu kali saat Simpan berhasil.'}</p><ul className="receiving-history">{preview.value.materials.map(m => <li key={m.ordinal}><strong>{m.product.label} · {m.quantity_base} {m.base_unit}</strong>{m.lots.map(l => <span key={l.lot_id}>{l.label}: saldo {l.available_before_quantity_base} → {l.available_after_quantity_base} {m.base_unit}</span>)}</li>)}</ul><h4>{deleting ? 'Hasil asal yang dibalik' : 'Hasil setelah pencatatan'}</h4><ul>{preview.value.outputs.map(o => <li key={o.product.value}>{o.product.label}: {o.quantity_base} {o.base_unit}</li>)}</ul></section>}
    <div className="receiving-actions"><button className={'btn btn-' + (deleting ? 'danger' : 'primary')} type="submit" disabled={held || completed.current || checking || !command || !currentPreview || !!previewError || !!preview?.value.blockers.length}>{completed.current ? 'Sudah disimpan' : busy ? 'Menyimpan…' : deleting ? 'Hapus Konversi' : editing ? 'Simpan Perubahan' : 'Simpan Konversi'}</button><button className="btn btn-outline-secondary" type="button" disabled={busy || uncertain} onClick={() => { if (guard.cancel()) onCancel(); }}>Batal</button></div>
  </form>;
}

export function LotConversionRecovery({ session, value, resolved, cancelled, access }: { session: Session; value: Pending; resolved: (ack: Schema['Applied']) => void; cancelled: (draft: Pending) => void; access: () => void }) {
  const [busy, setBusy] = useState(false), [error, setError] = useState(''); const lock = useRef(false), done = useRef(false);
  const check = useQuery({ queryKey: [...prefix(session), 'request', value.request_id], queryFn: ({ signal }) => call<Schema['Outcome']>('/requests/' + value.request_id, session, signal), retry: false, refetchOnWindowFocus: false, gcTime: 0 });
  const accept = useCallback((result: Schema['Outcome']) => {
    if (done.current) return;
    if (!result || typeof result !== 'object') throw new Error('Respons status belum dapat diverifikasi. Pengiriman baru tetap ditahan.');
    if ('state' in result) { if (result.state !== 'cancelled' || result.request_id !== value.request_id) throw new Error('Bukti penutupan permintaan tidak sesuai. Pengiriman baru tetap ditahan.'); done.current = true; cancelled(value); }
    else { if (!matchApplied(result, value.command)) throw new Error('Bukti transaksi tidak sesuai. Pengiriman baru tetap ditahan.'); done.current = true; resolved(result); }
  }, [value, cancelled, resolved]);
  useEffect(() => { if (check.data) { try { accept(check.data); } catch (e) { setError(e instanceof Error ? e.message : 'Bukti belum dapat dipastikan.'); } } if (accessChanged(check.error)) access(); }, [check.data, check.error, accept, access]);
  const send = async (operation: 'retry' | 'cancel') => {
    if (lock.current || done.current || check.isFetching) return; lock.current = true; setBusy(true); setError('');
    try { const result = await call<Schema['Outcome']>(operation === 'retry' ? '/apply' : '/cancel', session, undefined, value.command, true); accept(result); }
    catch (e) { setError(e instanceof Error ? e.message : 'Hasil belum dapat dipastikan.'); if (accessChanged(e)) access(); }
    finally { lock.current = false; setBusy(false); }
  };
  return <section className="receiving-section" aria-busy={busy || check.isFetching}><h2>Periksa hasil penyimpanan konversi</h2><p role="status">Pengiriman baru ditahan sampai hasil permintaan ini dipastikan.</p><dl className="receiving-facts"><div><dt>Produk</dt><dd>{value.display.label}</dd></div><div><dt>Tanggal</dt><dd>{date(value.display.date)}</dd></div><div><dt>Referensi</dt><dd>{value.display.reference}</dd></div></dl>{(error || check.isError) && <p role="alert">{error || (check.error instanceof Error ? check.error.message : 'Hasil belum dapat diperiksa.')}</p>}<p>Kirim ulang memakai isian dan identitas yang sama. Perbaiki isian menutup permintaan lama terlebih dahulu; tidak membalik transaksi yang sudah tercatat.</p><div className="receiving-actions"><button type="button" className="btn btn-outline-secondary" disabled={busy || check.isFetching} onClick={() => void check.refetch()}>Periksa lagi</button><button type="button" className="btn btn-outline-secondary" disabled={busy || check.isFetching} onClick={() => void send('retry')}>Kirim ulang yang sama</button><button type="button" className="btn btn-outline-secondary" disabled={busy || check.isFetching} onClick={() => void send('cancel')}>Perbaiki isian</button></div><details><summary>Identitas permintaan</summary><p>{value.request_id}</p></details></section>;
}

function Pagination({ page, size, total, more, busy, setPage, setSize, mobile, append }: { page: number; size: number; total: number; more: boolean; busy: boolean; setPage: (n: number) => void; setSize: (n: number) => void; mobile: boolean; append: () => void }) {
  return <div className="receiving-pagination"><label>Tampilkan<select aria-label="Jumlah per halaman" value={size} onChange={e => setSize(Number(e.target.value))}>{[10, 20, 50, 100].map(n => <option key={n}>{n}</option>)}</select></label><span>{total} catatan</span>{mobile ? more && <button type="button" disabled={busy} onClick={append}>Muat berikutnya</button> : <><button type="button" disabled={busy || page === 1} onClick={() => setPage(page - 1)}>Sebelumnya</button><span>Halaman {page}</span><button type="button" disabled={busy || !more} onClick={() => setPage(page + 1)}>Berikutnya</button></>}</div>;
}
function ConversionList({ session, create, access, held }: { session: Session; create: () => void; access: () => void; held: boolean }) {
  const mobile = useMobileList(), location = useLocation(); const [params, setParams] = useSearchParams();
  const filter = params.get('q') ?? '', rawPage = Number(params.get('page') ?? '1'), page = Number.isInteger(rawPage) && rawPage > 0 && rawPage <= 100000 ? rawPage : 1, rawSize = Number(params.get('per_page') ?? '20'), size = [10, 20, 50, 100].includes(rawSize) ? rawSize : 20;
  const [q, setQ] = useState(filter); useEffect(() => setQ(filter), [filter]);
  const change = (values: Record<string, string>) => setParams({ ...Object.fromEntries(params), ...values });
  const query = useInfiniteQuery({ queryKey: [...prefix(session), 'documents', filter, size, mobile ? 'append' : page], initialPageParam: mobile ? 1 : page, queryFn: ({ pageParam, signal }) => call<Schema['SummaryPage']>('/documents?' + new URLSearchParams({ q: filter, page: String(pageParam), per_page: String(size) }), session, signal), getNextPageParam: last => last.pagination.more ? last.pagination.page + 1 : undefined, retry: false, enabled: !held });
  useEffect(() => { if (accessChanged(query.error)) access(); }, [query.error, access]);
  const rows = [...new Map((query.data?.pages.flatMap(p => p.items) ?? []).map(row => [row.document_id, row])).values()], last = query.data?.pages.at(-1)?.pagination;
  const append = () => void query.fetchNextPage({ cancelRefetch: false }); const sentinel = useAppendObserver(mobile, !!query.hasNextPage, query.isFetching, query.isError, append);
  return <><div className="receiving-heading"><div><PageTitle as='h2'>Riwayat konversi</PageTitle><p>Pencatatan lot fisik, nilai pembukuan dan biaya batch produksi.</p></div>{session.capabilities.write && <button type="button" className="btn btn-primary" disabled={held} onClick={create}>Tambah Konversi</button>}</div><form className="receiving-filter" onSubmit={e => { e.preventDefault(); change({ page: '1', q: q.trim() }); }}><label>Cari konversi<input maxLength={120} value={q} onChange={e => setQ(e.target.value)} /></label><button className="btn btn-outline-secondary" disabled={held}>Cari</button></form>
    {!query.data ? <State error={query.error} retry={() => void query.refetch()} /> : <><ul className="receiving-list">{rows.map((row, index) => {
      const content = <><div><strong>{row.product.label}</strong><span>{row.number}</span></div><div><span>{date(row.date)} · {row.warehouse.label}</span><span className="receiving-badge">{{ active: 'Aktif', replaced: 'Diganti', deleted: 'Dihapus' }[row.status]}</span></div><strong>{row.quantity} {row.unit}</strong></>;
      return <Fragment key={row.document_id}>{mobile && row.date.slice(0, 7) !== rows[index - 1]?.date.slice(0, 7) && <li className="receiving-month"><h3>{new Intl.DateTimeFormat('id-ID', { month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(row.date + 'T00:00:00Z'))}</h3></li>}<li>{row.detail_path === BASE + '/dokumen/' + row.document_id ? <Link className="lot-document-button" to={'/dokumen/' + row.document_id} state={{ returnTo: location.pathname + location.search }}>{content}</Link> : row.detail_path === BASE + '/' + row.document_id ? <a className="lot-document-button" href={row.detail_path}>{content}</a> : <div className="lot-document-button" aria-disabled="true">{content}<small>Tautan dokumen belum tersedia.</small></div>}</li></Fragment>;
    })}</ul>{!rows.length && <p className="receiving-empty">Belum ada konversi yang cocok.</p>}{query.isError && <State error={query.error} retry={() => void query.refetch()} />}<div ref={sentinel} aria-hidden="true" /><Pagination page={page} size={size} total={last?.total ?? 0} more={mobile ? !!query.hasNextPage : !!last?.more} busy={query.isFetching} setPage={n => change({ page: String(n) })} setSize={n => change({ per_page: String(n), page: '1' })} mobile={mobile} append={append} /></>}
  </>;
}
function ConversionDetail({ session, id, back, access, held }: { session: Session; id: string; back: () => void; access: () => void; held: boolean }) {
  const location = useLocation();
  const detail = useQuery({ queryKey: [...prefix(session), 'document', id], queryFn: ({ signal }) => call<Schema['Detail']>('/documents/' + id, session, signal), retry: false, enabled: !held });
  const [page, setPage] = useState(1), [size, setSize] = useState(20); const mobile = useMobileList();
  const history = useInfiniteQuery({ queryKey: [...prefix(session), 'history', id, size, mobile ? 'append' : page], initialPageParam: mobile ? 1 : page, queryFn: ({ pageParam, signal }) => call<Schema['HistoryPage']>('/documents/' + id + '/history?' + new URLSearchParams({ page: String(pageParam), per_page: String(size) }), session, signal), getNextPageParam: last => last.pagination.more ? last.pagination.page + 1 : undefined, retry: false, enabled: !held && !!detail.data });
  useEffect(() => { if (accessChanged(detail.error) || accessChanged(history.error)) access(); }, [detail.error, history.error, access]);
  const entries = [...new Map((history.data?.pages.flatMap(p => p.items) ?? []).map(row => [row.event_id, row])).values()], last = history.data?.pages.at(-1)?.pagination;
  const append = () => void history.fetchNextPage({ cancelRefetch: false }); const sentinel = useAppendObserver(mobile, !!history.hasNextPage, history.isFetching, history.isError, append);
  const d = detail.data;
  return <><div className="receiving-heading"><h2>{d?.summary.number ?? 'Detail konversi'}</h2>{!hasShellHeading() && <button type="button" className="btn btn-outline-secondary" onClick={back}>← Kembali</button>}</div>{!d ? <State error={detail.error} retry={() => void detail.refetch()} /> : <><section className="receiving-section"><dl className="receiving-facts"><div><dt>Tanggal</dt><dd>{date(d.input.date)}</dd></div><div><dt>Gudang</dt><dd>{d.summary.warehouse.label}</dd></div><div><dt>Produk</dt><dd>{d.summary.product.label}</dd></div><div><dt>Hasil utama</dt><dd>{d.input.output.quantity} {d.input.output.unit}</dd></div><div><dt>Referensi</dt><dd>{d.input.reference}</dd></div><div><dt>Status</dt><dd>{{ active: 'Aktif', deleted: 'Dihapus', replaced: 'Diganti' }[d.summary.status]}</dd></div></dl><h3>Bahan dan pilihan lot</h3><ol className="receiving-history">{d.preview.materials.map(m => <li key={m.ordinal}><strong>{m.product.label} · {m.quantity} {m.unit}</strong><span>Snapshot satuan {m.ratio_source} {m.unit} = {m.ratio_base} {m.base_unit}</span>{m.lots.map(lot => <span key={lot.lot_id}>{lot.label}: {lot.quantity_base} {m.base_unit} · biaya batch {rupiah(lot.operational_cost_minor)}</span>)}</li>)}</ol><div className="receiving-actions">{(['update', 'delete'] as const).map(action => session.capabilities.write && !held && (d.actions[action].allowed ? <Link key={action} className={'btn btn-outline-' + (action === 'delete' ? 'danger' : 'secondary')} to={'/dokumen/' + id + '/' + (action === 'delete' ? 'hapus' : 'ubah')} state={location.state}>{action === 'delete' ? 'Hapus' : 'Ubah'}</Link> : <span key={action} className="receiving-hold">{action === 'update' ? 'Ubah' : 'Hapus'}: {d.actions[action].reason || 'Tidak tersedia pada status ini.'}</span>))}</div></section><CostImpact data={costImpactView(d.preview)} /><section className="receiving-section"><h3>Riwayat perubahan</h3>{!history.data ? <State error={history.error} retry={() => void history.refetch()} /> : <><ol className="receiving-history">{entries.map(entry => <li key={entry.event_id}><strong>Versi {entry.revision} · {{ create: 'Dibuat', update: 'Diubah', delete: 'Dihapus' }[entry.action]}</strong><span>{entry.actor_label} · {entry.recorded_at}</span>{entry.reason && <p>{entry.reason}</p>}<span>{entry.journal_ids.length} jurnal · {entry.stock_document_ids.length} dokumen stok</span></li>)}</ol>{history.isError && <State error={history.error} retry={() => void history.refetch()} />}<div ref={sentinel} aria-hidden="true" /><Pagination page={page} size={size} total={last?.total ?? 0} more={mobile ? !!history.hasNextPage : !!last?.more} busy={history.isFetching} setPage={setPage} setSize={n => { setSize(n); setPage(1); }} mobile={mobile} append={append} /></>}</section></>}
  </>;
}
function ConversionEditor({ session, id, action, draft, held, access, applied, uncertain, cancel }: { session: Session; id: string; action: 'update' | 'delete'; draft?: Pending; held: boolean; access: () => void; applied: (value: Schema['Applied']) => void; uncertain: (value: Pending) => void; cancel: () => void }) {
  const query = useQuery({ queryKey: [...prefix(session), 'document', id], queryFn: ({ signal }) => call<Schema['Detail']>('/documents/' + id, session, signal), retry: false, enabled: !held, refetchOnWindowFocus: false });
  useEffect(() => { if (accessChanged(query.error)) access(); }, [query.error, access]);
  if (!query.data) return <State error={query.error} retry={() => void query.refetch()} />;
  return <LotConversionForm session={session} stored={query.data} action={action} editor={editorFromDetail(query.data, session)} draft={draft} contextHeld={held} onAccessLost={access} onApplied={applied} onUncertain={uncertain} onCancel={cancel} />;
}
function Workspace({ session, contextHeld = false }: { session: Session; contextHeld?: boolean }) {
  const cache = useQueryClient(), location = useLocation(), navigate = useNavigate(); const [held, setHeld] = useState<Pending | InvalidPending | null>(() => pending(session)), [draft, setDraft] = useState<Pending>(), [lost, setLost] = useState(false);
  const match = location.pathname.match(/^\/dokumen\/([0-9a-f-]{36})(?:\/(ubah|hapus))?$/), document = match?.[1] ?? '';
  const action = match?.[2] === 'ubah' ? 'update' : match?.[2] === 'hapus' ? 'delete' : undefined;
  const screen = location.pathname === '/' ? 'list' : location.pathname === '/baru' ? 'create' : match ? action ? 'edit' : 'detail' : 'unknown';
  useShellHeading(location.pathname, listReturn(location.state?.returnTo));
  const access = useCallback(() => setLost(true), []); const contextLost = lost || contextHeld;
  const resolved = useCallback((ack: Schema['Applied']) => { if (!forget(session)) { setHeld({ invalid: true, message: 'Transaksi sudah tercatat, tetapi catatan browser belum dapat dibersihkan. Jangan membuat pengganti.' }); return; } setHeld(null); setDraft(undefined); cache.removeQueries({ queryKey: [...prefix(session), 'document', ack.document_id], exact: true }); void cache.invalidateQueries({ queryKey: prefix(session) }); navigate('/dokumen/' + ack.document_id, { replace: true, state: location.state }); }, [session, cache, navigate, location.state]);
  const cancelled = useCallback((value: Pending) => { if (!forget(session)) { setHeld({ invalid: true, message: 'Permintaan sudah ditutup, tetapi catatan browser belum dapat dibersihkan. Pengiriman baru ditahan.' }); return; } setHeld(null); setDraft(value); navigate(value.command.action === 'create' ? '/baru' : '/dokumen/' + value.document_id + '/' + (value.command.action === 'delete' ? 'hapus' : 'ubah'), { replace: true }); }, [session, navigate]);
  if (held) return 'invalid' in held ? <State error={new Error(held.message)} /> : contextLost ? <State error={new Error('Akses atau perusahaan berubah. Permintaan lama tetap disimpan; buka kembali pada perusahaan yang benar.')} /> : <LotConversionRecovery session={session} value={held} resolved={resolved} cancelled={cancelled} access={access} />;
  return <>{contextLost && screen !== 'create' && screen !== 'edit' && <p role="alert" className="receiving-error">Akses atau perusahaan berubah. Buka kembali halaman pada konteks yang benar.</p>}{screen === 'create' ? <LotConversionForm key={draft?.request_id ?? 'new'} session={session} draft={draft} contextHeld={contextLost} onCancel={() => { setDraft(undefined); navigate(listReturn(location.state?.returnTo)); }} onApplied={resolved} onUncertain={setHeld} onAccessLost={access} /> : screen === 'edit' && action ? <ConversionEditor key={document + ':' + action + ':' + (draft?.request_id ?? '')} session={session} id={document} action={action} draft={draft} held={contextLost} access={access} applied={resolved} uncertain={setHeld} cancel={() => { setDraft(undefined); navigate('/dokumen/' + document, { state: location.state }); }} /> : screen === 'detail' ? <ConversionDetail session={session} id={document} held={contextLost} back={() => navigate(listReturn(location.state?.returnTo))} access={access} /> : screen === 'list' ? <ConversionList session={session} held={contextLost} create={() => { setDraft(undefined); navigate('/baru', { state: { returnTo: location.pathname + location.search } }); }} access={access} /> : <State error={new Error('Halaman konversi ini belum tersedia. Gunakan daftar konversi atau tautan dokumen sumber yang sah.')} />}</>;
}
/** Standalone subtree. The parent owns routing, shell and release activation. */
export function LotConversionApplication({ parent, contextHeld = false }: { parent: Session; contextHeld?: boolean }) {
  const firstContext = useRef(sessionKey(parent)); const [boot, setBoot] = useState<Session | null>(null);
  const query = useQuery({ queryKey: ['lot-conversion-bootstrap', ...scope(parent)], queryFn: async ({ signal }) => { const value = await call<Session>('/bootstrap', parent, signal); if (!validSession(value)) throw new Error('Respons akses konversi belum sesuai. Muat ulang sebelum melanjutkan.'); return value; }, enabled: !contextHeld, retry: false });
  const changed = contextHeld || firstContext.current !== sessionKey(parent) || !!query.data && (query.data.actor_id !== parent.actor_id || query.data.company_id !== parent.company_id || !query.data.capabilities.read) || accessChanged(query.error);
  useEffect(() => { if (query.data && !changed && query.data.capabilities.read && query.data !== boot) setBoot(query.data); }, [query.data, changed, boot]);
  return <div className="receiving-app lot-conversion-application"><header className="receiving-heading"><div>{!hasShellHeading() && <PageTitle>Konversi Produk</PageTitle>}<p>Pilihan lot dan dua dasar biaya yang terpisah.</p></div></header>{boot ? <Workspace session={boot} contextHeld={!!changed} /> : changed ? <State error={new Error('Perusahaan atau akses berubah. Buka kembali halaman.')} /> : query.data && !query.data.capabilities.read ? <State error={new Error('Akun ini tidak memiliki akses membaca konversi.')} /> : <State error={query.error} retry={() => void query.refetch()} />}</div>;
}

/** The first view pins the company UUID supplied by the authenticated shell.
 * Changing that hint requires reopening the page; an old reply cannot hydrate
 * the new context. Standalone callers with a real Session use Application. */
export function LotConversionBootstrap({ companyHint }: { companyHint?: string }) {
  const captured = useRef(companyHint), changedHint = useRef(false), cache = useQueryClient();
  if (companyHint !== captured.current) changedHint.current = true;
  const valid = validCompanyHint(captured.current), key = ['lot-conversion-initial-bootstrap', captured.current];
  const query = useQuery({ queryKey: key, queryFn: ({ signal }) => readBootstrap(captured.current!, signal), enabled: valid && !changedHint.current, retry: false, refetchOnWindowFocus: false });
  useEffect(() => { if (changedHint.current) void cache.cancelQueries({ queryKey: ['lot-conversion-initial-bootstrap', captured.current], exact: true }); }, [companyHint, cache]);
  const first = useRef<Session | null>(null);
  const held = !valid || changedHint.current || accessChanged(query.error) || !!query.data && query.data.company_id !== captured.current;
  if (!held && query.data && !first.current) first.current = query.data;
  if (first.current) return <LotConversionApplication parent={held ? first.current : query.data ?? first.current} contextHeld={held} />;
  const error = !valid ? new Error('Identitas perusahaan pada halaman tidak sah. Buka kembali halaman untuk melanjutkan.') : changedHint.current ? new Error('Perusahaan halaman berubah saat dimuat. Buka kembali halaman pada perusahaan yang benar.') : query.error;
  return <div className="receiving-app lot-conversion-application"><PageTitle>Konversi Produk</PageTitle><State error={error} retry={held ? undefined : () => void query.refetch()} /></div>;
}
