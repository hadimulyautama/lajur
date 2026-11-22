CREATE TABLE IF NOT EXISTS trade_documents(
 id TEXT PRIMARY KEY, side TEXT NOT NULL CHECK(side IN ('sale','purchase')),
 kind TEXT NOT NULL CHECK(kind IN ('quote','order','delivery','invoice','return','payment','advance','memo')),
 number TEXT NOT NULL UNIQUE, effective_date TEXT NOT NULL, due_date TEXT,
 contact_id TEXT NOT NULL REFERENCES contacts(id), description TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('draft','open','accepted','rejected','cancelled','posted','void')),
 subtotal_minor INTEGER NOT NULL CHECK(subtotal_minor>=0), tax_minor INTEGER NOT NULL CHECK(tax_minor>=0),
 shipping_minor INTEGER NOT NULL DEFAULT 0 CHECK(shipping_minor>=0),
 withholding_minor INTEGER NOT NULL DEFAULT 0 CHECK(withholding_minor>=0),
 total_minor INTEGER NOT NULL CHECK(total_minor>0 AND total_minor<=100000000000000),
 ledger_document_id TEXT UNIQUE REFERENCES documents(id), source_id TEXT REFERENCES trade_documents(id),
 reversed_by TEXT REFERENCES trade_documents(id), created_by TEXT NOT NULL REFERENCES users(id),
 created_at TEXT NOT NULL, metadata_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS trade_by_date ON trade_documents(side,kind,effective_date);
CREATE TABLE IF NOT EXISTS trade_lines(
 id TEXT PRIMARY KEY, trade_document_id TEXT NOT NULL REFERENCES trade_documents(id), sequence INTEGER NOT NULL,
 product_id TEXT NOT NULL REFERENCES products(id), description TEXT NOT NULL,
 warehouse_id TEXT, account_id TEXT NOT NULL REFERENCES accounts(id),
 quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0), unit_price_minor INTEGER NOT NULL CHECK(unit_price_minor>=0),
 discount_minor INTEGER NOT NULL DEFAULT 0 CHECK(discount_minor>=0),
 tax_basis_points INTEGER NOT NULL DEFAULT 0 CHECK(tax_basis_points BETWEEN 0 AND 10000),
 net_minor INTEGER NOT NULL CHECK(net_minor>=0), tax_minor INTEGER NOT NULL CHECK(tax_minor>=0),
 total_minor INTEGER NOT NULL CHECK(total_minor>=0), cost_minor INTEGER NOT NULL DEFAULT 0 CHECK(cost_minor>=0),
 UNIQUE(trade_document_id,sequence)
);
CREATE TABLE IF NOT EXISTS trade_line_links(
 source_line_id TEXT NOT NULL REFERENCES trade_lines(id), target_line_id TEXT NOT NULL UNIQUE REFERENCES trade_lines(id),
 quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0), relation TEXT NOT NULL CHECK(relation IN ('conversion','return')),
 PRIMARY KEY(source_line_id,target_line_id)
);
CREATE TABLE IF NOT EXISTS trade_bundle_links(
 line_id TEXT PRIMARY KEY REFERENCES trade_lines(id), issue_id TEXT NOT NULL REFERENCES inventory_bundle_issues(id),
 bundle_version_id TEXT NOT NULL REFERENCES inventory_bundle_versions(id), return_id TEXT REFERENCES inventory_bundle_returns(id)
);
CREATE TRIGGER IF NOT EXISTS trade_bundle_links_no_update BEFORE UPDATE ON trade_bundle_links
BEGIN SELECT RAISE(ABORT,'Snapshot komposisi paket immutable'); END;
CREATE TRIGGER IF NOT EXISTS trade_bundle_links_no_delete BEFORE DELETE ON trade_bundle_links
BEGIN SELECT RAISE(ABORT,'Snapshot komposisi paket immutable'); END;
CREATE TABLE IF NOT EXISTS trade_allocations(
 id TEXT PRIMARY KEY, payment_id TEXT NOT NULL REFERENCES trade_documents(id), invoice_id TEXT NOT NULL REFERENCES trade_documents(id),
 amount_minor INTEGER NOT NULL CHECK(amount_minor>0), UNIQUE(payment_id,invoice_id)
);
CREATE INDEX IF NOT EXISTS trade_allocations_invoice ON trade_allocations(invoice_id);
CREATE TABLE IF NOT EXISTS trade_refunds(
 id TEXT PRIMARY KEY, refund_id TEXT NOT NULL UNIQUE REFERENCES trade_documents(id),
 invoice_id TEXT NOT NULL REFERENCES trade_documents(id), amount_minor INTEGER NOT NULL CHECK(amount_minor>0)
);
CREATE TABLE IF NOT EXISTS trade_advance_applications(
 id TEXT PRIMARY KEY, advance_id TEXT NOT NULL REFERENCES trade_documents(id),
 invoice_id TEXT NOT NULL REFERENCES trade_documents(id), document_id TEXT NOT NULL UNIQUE REFERENCES trade_documents(id),
 amount_minor INTEGER NOT NULL CHECK(amount_minor>0)
);
CREATE TABLE IF NOT EXISTS trade_revisions(
 id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES trade_documents(id), actor_id TEXT NOT NULL REFERENCES users(id),
 action TEXT NOT NULL, payload_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trade_schedules(
 id TEXT PRIMARY KEY, name TEXT NOT NULL, frequency TEXT NOT NULL CHECK(frequency IN ('week','month')),
 interval_count INTEGER NOT NULL CHECK(interval_count BETWEEN 1 AND 52), start_date TEXT NOT NULL,
 end_date TEXT, maximum_runs INTEGER, runs_completed INTEGER NOT NULL DEFAULT 0,
 next_due_date TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
 template_json TEXT NOT NULL, created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trade_schedule_runs(
 schedule_id TEXT NOT NULL REFERENCES trade_schedules(id), due_date TEXT NOT NULL,
 document_id TEXT NOT NULL UNIQUE REFERENCES trade_documents(id), created_at TEXT NOT NULL,
 PRIMARY KEY(schedule_id,due_date)
);
CREATE TRIGGER IF NOT EXISTS trade_no_financial_rewrite BEFORE UPDATE ON trade_documents
WHEN OLD.status IN ('posted','void') AND (
 OLD.side IS NOT NEW.side OR OLD.kind IS NOT NEW.kind OR OLD.number IS NOT NEW.number
 OR OLD.effective_date IS NOT NEW.effective_date OR OLD.due_date IS NOT NEW.due_date
 OR OLD.contact_id IS NOT NEW.contact_id OR OLD.description IS NOT NEW.description
 OR OLD.subtotal_minor IS NOT NEW.subtotal_minor OR OLD.tax_minor IS NOT NEW.tax_minor
 OR OLD.shipping_minor IS NOT NEW.shipping_minor OR OLD.withholding_minor IS NOT NEW.withholding_minor
 OR OLD.total_minor IS NOT NEW.total_minor OR OLD.ledger_document_id IS NOT NEW.ledger_document_id
 OR OLD.source_id IS NOT NEW.source_id OR OLD.created_by IS NOT NEW.created_by
 OR OLD.created_at IS NOT NEW.created_at OR OLD.metadata_json IS NOT NEW.metadata_json)
BEGIN SELECT RAISE(ABORT,'Dokumen perdagangan posted immutable'); END;
CREATE TRIGGER IF NOT EXISTS trade_no_delete BEFORE DELETE ON trade_documents
BEGIN SELECT RAISE(ABORT,'Histori perdagangan tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS trade_valid_void BEFORE UPDATE OF status,reversed_by ON trade_documents
WHEN OLD.status IN ('posted','void') AND NOT (
 (OLD.status=NEW.status AND OLD.reversed_by IS NEW.reversed_by)
 OR (OLD.status='posted' AND NEW.status='void' AND OLD.reversed_by IS NULL AND NEW.reversed_by IS NOT NULL
 AND EXISTS(SELECT 1 FROM trade_documents r JOIN documents d ON d.id=OLD.ledger_document_id
 WHERE r.id=NEW.reversed_by AND r.status='posted' AND d.status='void' AND d.reversed_by=r.ledger_document_id)))
BEGIN SELECT RAISE(ABORT,'Void perdagangan wajib memiliki jurnal pembalik'); END;
CREATE TRIGGER IF NOT EXISTS trade_lines_no_update BEFORE UPDATE ON trade_lines
WHEN (SELECT status FROM trade_documents WHERE id=OLD.trade_document_id) IN ('posted','void')
 OR (SELECT status FROM trade_documents WHERE id=NEW.trade_document_id) IN ('posted','void')
BEGIN SELECT RAISE(ABORT,'Baris perdagangan posted immutable'); END;
CREATE TRIGGER IF NOT EXISTS trade_lines_no_delete BEFORE DELETE ON trade_lines
WHEN (SELECT status FROM trade_documents WHERE id=OLD.trade_document_id) IN ('posted','void')
BEGIN SELECT RAISE(ABORT,'Baris perdagangan posted immutable'); END;
CREATE TRIGGER IF NOT EXISTS trade_lines_no_insert BEFORE INSERT ON trade_lines
WHEN (SELECT status FROM trade_documents WHERE id=NEW.trade_document_id) IN ('posted','void')
BEGIN SELECT RAISE(ABORT,'Baris perdagangan posted immutable'); END;
CREATE TRIGGER IF NOT EXISTS trade_allocations_no_update BEFORE UPDATE ON trade_allocations
BEGIN SELECT RAISE(ABORT,'Alokasi pembayaran immutable'); END;
CREATE TRIGGER IF NOT EXISTS trade_allocations_no_delete BEFORE DELETE ON trade_allocations
BEGIN SELECT RAISE(ABORT,'Alokasi pembayaran immutable'); END;
CREATE TRIGGER IF NOT EXISTS trade_links_no_update BEFORE UPDATE ON trade_line_links
BEGIN SELECT RAISE(ABORT,'Provenance perdagangan immutable'); END;
CREATE TRIGGER IF NOT EXISTS trade_links_no_delete BEFORE DELETE ON trade_line_links
BEGIN SELECT RAISE(ABORT,'Provenance perdagangan immutable'); END;
CREATE TRIGGER IF NOT EXISTS trade_revisions_no_update BEFORE UPDATE ON trade_revisions
BEGIN SELECT RAISE(ABORT,'Revisi perdagangan append-only'); END;
CREATE TRIGGER IF NOT EXISTS trade_revisions_no_delete BEFORE DELETE ON trade_revisions
BEGIN SELECT RAISE(ABORT,'Revisi perdagangan append-only'); END;
