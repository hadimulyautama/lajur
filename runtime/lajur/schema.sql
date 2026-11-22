PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS schema_versions(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS company(
 id INTEGER PRIMARY KEY CHECK(id=1), name TEXT NOT NULL, currency TEXT NOT NULL CHECK(currency='IDR'),
 inventory_method TEXT NOT NULL CHECK(inventory_method='AVERAGING'), lock_date TEXT,
 conversion_date TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users(
 id TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE COLLATE NOCASE, name TEXT NOT NULL,
 password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('owner','accountant','viewer')),
 active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions(
 token_hash TEXT PRIMARY KEY, user_id TEXT REFERENCES users(id), csrf TEXT NOT NULL,
 expires_at INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS login_attempts(
 id INTEGER PRIMARY KEY, identity_hash TEXT NOT NULL, attempted_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS login_attempt_window ON login_attempts(identity_hash,attempted_at);
CREATE TABLE IF NOT EXISTS accounts(
 id TEXT PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
 kind TEXT NOT NULL CHECK(kind IN ('asset','liability','equity','revenue','expense')),
 system_role TEXT UNIQUE, parent_id TEXT REFERENCES accounts(id), active INTEGER NOT NULL DEFAULT 1,
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS contacts(
 id TEXT PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
 kind TEXT NOT NULL CHECK(kind IN ('customer','vendor','other')), email TEXT NOT NULL DEFAULT '',
 address TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS products(
 id TEXT PRIMARY KEY, sku TEXT NOT NULL UNIQUE, name TEXT NOT NULL, unit TEXT NOT NULL,
 price_minor INTEGER NOT NULL CHECK(price_minor>=0 AND price_minor<=100000000000000),
 inventory_tracked INTEGER NOT NULL DEFAULT 0 CHECK(inventory_tracked=0),
 revenue_account_id TEXT NOT NULL REFERENCES accounts(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS documents(
 id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('invoice','payment','expense','manual','reversal','opening')),
 number TEXT NOT NULL UNIQUE, effective_date TEXT NOT NULL,
 contact_id TEXT REFERENCES contacts(id), description TEXT NOT NULL,
 total_minor INTEGER NOT NULL CHECK(total_minor>0 AND total_minor<=100000000000000),
 status TEXT NOT NULL CHECK(status IN ('posted','void')), created_at TEXT NOT NULL,
 source_created_at TEXT, source_updated_at TEXT, created_by TEXT NOT NULL REFERENCES users(id),
 due_date TEXT, reversed_by TEXT UNIQUE REFERENCES documents(id),
 source_system TEXT NOT NULL DEFAULT 'synthetic', source_company TEXT NOT NULL DEFAULT 'demo'
);
CREATE TABLE IF NOT EXISTS document_lines(
 id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id), sequence INTEGER NOT NULL,
 product_id TEXT REFERENCES products(id), description TEXT NOT NULL,
 quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0), unit_price_minor INTEGER NOT NULL,
 amount_minor INTEGER NOT NULL CHECK(amount_minor>0), account_id TEXT REFERENCES accounts(id),
 UNIQUE(document_id,sequence)
);
CREATE TABLE IF NOT EXISTS document_links(
 source_document_id TEXT NOT NULL REFERENCES documents(id), target_document_id TEXT NOT NULL REFERENCES documents(id),
 relation TEXT NOT NULL, amount_minor INTEGER CHECK(amount_minor>0),
 PRIMARY KEY(source_document_id,target_document_id,relation), CHECK(source_document_id<>target_document_id)
);
CREATE TRIGGER IF NOT EXISTS immutable_document_fields BEFORE UPDATE ON documents
WHEN OLD.kind IS NOT NEW.kind OR OLD.number IS NOT NEW.number OR OLD.effective_date IS NOT NEW.effective_date
 OR OLD.contact_id IS NOT NEW.contact_id OR OLD.description IS NOT NEW.description OR OLD.total_minor IS NOT NEW.total_minor
 OR OLD.created_at IS NOT NEW.created_at OR OLD.created_by IS NOT NEW.created_by OR OLD.due_date IS NOT NEW.due_date
 OR OLD.source_system IS NOT NEW.source_system OR OLD.source_company IS NOT NEW.source_company
 OR OLD.source_created_at IS NOT NEW.source_created_at OR OLD.source_updated_at IS NOT NEW.source_updated_at
BEGIN SELECT RAISE(ABORT,'Isi dokumen posted immutable; gunakan pembalik'); END;
CREATE TRIGGER IF NOT EXISTS valid_document_reversal BEFORE UPDATE OF status,reversed_by ON documents
WHEN NOT (OLD.status='posted' AND OLD.reversed_by IS NULL AND NEW.status='void' AND NEW.reversed_by IS NOT NULL
 AND EXISTS(SELECT 1 FROM journal_entries r JOIN journal_entries o ON r.reversal_of=o.id
  WHERE r.document_id=NEW.reversed_by AND o.document_id=OLD.id AND r.state='posted'))
BEGIN SELECT RAISE(ABORT,'Pembatalan wajib memiliki jurnal pembalik terposting'); END;
CREATE TRIGGER IF NOT EXISTS immutable_document_delete BEFORE DELETE ON documents
BEGIN SELECT RAISE(ABORT,'Dokumen posted tidak dapat dihapus'); END;
CREATE TABLE IF NOT EXISTS journal_entries(
 id TEXT PRIMARY KEY, document_id TEXT NOT NULL UNIQUE REFERENCES documents(id), effective_date TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('draft','posted')), description TEXT NOT NULL,
 reversal_of TEXT UNIQUE REFERENCES journal_entries(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS journal_lines(
 id TEXT PRIMARY KEY, entry_id TEXT NOT NULL REFERENCES journal_entries(id), account_id TEXT NOT NULL REFERENCES accounts(id),
 debit_minor INTEGER NOT NULL DEFAULT 0 CHECK(debit_minor>=0 AND debit_minor<=100000000000000),
 credit_minor INTEGER NOT NULL DEFAULT 0 CHECK(credit_minor>=0 AND credit_minor<=100000000000000),
 description TEXT NOT NULL,
 CHECK((debit_minor>0 AND credit_minor=0) OR (credit_minor>0 AND debit_minor=0))
);
CREATE INDEX IF NOT EXISTS journal_period ON journal_entries(effective_date,state);
CREATE INDEX IF NOT EXISTS journal_account ON journal_lines(account_id,entry_id);
CREATE TRIGGER IF NOT EXISTS balanced_post BEFORE UPDATE OF state ON journal_entries
WHEN NEW.state='posted' AND (SELECT COUNT(*)<2 OR COALESCE(SUM(debit_minor),0)<>COALESCE(SUM(credit_minor),0) FROM journal_lines WHERE entry_id=NEW.id)
BEGIN SELECT RAISE(ABORT,'Jurnal harus memiliki dua baris dan debit = kredit'); END;
CREATE TRIGGER IF NOT EXISTS no_direct_post BEFORE INSERT ON journal_entries WHEN NEW.state='posted'
BEGIN SELECT RAISE(ABORT,'Gunakan draft kemudian posting'); END;
CREATE TRIGGER IF NOT EXISTS immutable_entry_update BEFORE UPDATE ON journal_entries WHEN OLD.state='posted'
BEGIN SELECT RAISE(ABORT,'Jurnal posted tidak dapat diubah'); END;
CREATE TRIGGER IF NOT EXISTS immutable_entry_delete BEFORE DELETE ON journal_entries WHEN OLD.state='posted'
BEGIN SELECT RAISE(ABORT,'Jurnal posted tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS immutable_line_insert BEFORE INSERT ON journal_lines WHEN (SELECT state FROM journal_entries WHERE id=NEW.entry_id)='posted'
BEGIN SELECT RAISE(ABORT,'Jurnal posted tidak dapat diubah'); END;
CREATE TRIGGER IF NOT EXISTS immutable_line_update BEFORE UPDATE ON journal_lines WHEN (SELECT state FROM journal_entries WHERE id=OLD.entry_id)='posted' OR (SELECT state FROM journal_entries WHERE id=NEW.entry_id)='posted'
BEGIN SELECT RAISE(ABORT,'Jurnal posted tidak dapat diubah'); END;
CREATE TRIGGER IF NOT EXISTS immutable_line_delete BEFORE DELETE ON journal_lines WHEN (SELECT state FROM journal_entries WHERE id=OLD.entry_id)='posted'
BEGIN SELECT RAISE(ABORT,'Jurnal posted tidak dapat diubah'); END;
CREATE TRIGGER IF NOT EXISTS immutable_document_line_insert BEFORE INSERT ON document_lines WHEN EXISTS(SELECT 1 FROM journal_entries WHERE document_id=NEW.document_id AND state='posted')
BEGIN SELECT RAISE(ABORT,'Baris dokumen posted immutable'); END;
CREATE TRIGGER IF NOT EXISTS immutable_document_line_update BEFORE UPDATE ON document_lines WHEN EXISTS(SELECT 1 FROM journal_entries WHERE document_id IN (OLD.document_id,NEW.document_id) AND state='posted')
BEGIN SELECT RAISE(ABORT,'Baris dokumen posted immutable'); END;
CREATE TRIGGER IF NOT EXISTS immutable_document_line_delete BEFORE DELETE ON document_lines WHEN EXISTS(SELECT 1 FROM journal_entries WHERE document_id=OLD.document_id AND state='posted')
BEGIN SELECT RAISE(ABORT,'Baris dokumen posted immutable'); END;
CREATE TABLE IF NOT EXISTS idempotency_keys(
 key TEXT PRIMARY KEY, actor_id TEXT NOT NULL REFERENCES users(id), action TEXT NOT NULL,
 request_hash TEXT NOT NULL, result_id TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_events(
 sequence INTEGER PRIMARY KEY AUTOINCREMENT, actor_id TEXT REFERENCES users(id), action TEXT NOT NULL,
 entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, payload_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit_events BEGIN SELECT RAISE(ABORT,'Audit append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit_events BEGIN SELECT RAISE(ABORT,'Audit append-only'); END;
CREATE TABLE IF NOT EXISTS settings_versions(
 id TEXT PRIMARY KEY, actor_id TEXT NOT NULL REFERENCES users(id), payload_json TEXT NOT NULL, created_at TEXT NOT NULL
);
-- Future history preservation contracts; no importer or external extraction endpoint exists.
CREATE TABLE IF NOT EXISTS import_batches(
 id TEXT PRIMARY KEY, source_system TEXT NOT NULL, source_company TEXT NOT NULL,
 authority TEXT NOT NULL CHECK(authority IN ('historical_ledger','validated_replay')),
 status TEXT NOT NULL CHECK(status IN ('staged','validated','reconciled','rejected')),
 manifest_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS source_records(
 id TEXT PRIMARY KEY, batch_id TEXT NOT NULL REFERENCES import_batches(id), source_system TEXT NOT NULL,
 source_company TEXT NOT NULL, entity_type TEXT NOT NULL, source_id TEXT NOT NULL,
 payload_json TEXT NOT NULL, payload_sha256 TEXT NOT NULL, source_created_at TEXT, source_updated_at TEXT,
 UNIQUE(source_system,source_company,entity_type,source_id)
);
CREATE TABLE IF NOT EXISTS source_mappings(
 source_record_id TEXT PRIMARY KEY REFERENCES source_records(id), target_type TEXT NOT NULL, target_id TEXT NOT NULL,
 posting_authority TEXT NOT NULL CHECK(posting_authority IN ('non_posting_document','historical_ledger','validated_replay'))
);
CREATE TABLE IF NOT EXISTS source_record_versions(
 id TEXT PRIMARY KEY, source_record_id TEXT NOT NULL REFERENCES source_records(id), payload_json TEXT NOT NULL,
 payload_sha256 TEXT NOT NULL, source_updated_at TEXT, archived_at TEXT NOT NULL,
 UNIQUE(source_record_id,payload_sha256)
);
CREATE TABLE IF NOT EXISTS historical_comparatives(
 id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id), period_end TEXT NOT NULL,
 balance_minor INTEGER NOT NULL, source_record_id TEXT REFERENCES source_records(id),
 UNIQUE(account_id,period_end)
);
CREATE TABLE IF NOT EXISTS attachments(
 id TEXT PRIMARY KEY, document_id TEXT REFERENCES documents(id), source_record_id TEXT REFERENCES source_records(id),
 filename TEXT NOT NULL, content_sha256 TEXT NOT NULL, byte_length INTEGER NOT NULL, archive_path TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS assets(
 id TEXT PRIMARY KEY, name TEXT NOT NULL, acquisition_date TEXT NOT NULL, cost_minor INTEGER NOT NULL,
 residual_minor INTEGER NOT NULL, useful_life_months INTEGER NOT NULL, method TEXT NOT NULL,
 source_record_id TEXT REFERENCES source_records(id)
);
CREATE TABLE IF NOT EXISTS asset_events(
 id TEXT PRIMARY KEY, asset_id TEXT NOT NULL REFERENCES assets(id), effective_date TEXT NOT NULL,
 event_type TEXT NOT NULL CHECK(event_type IN ('acquisition','depreciation','upgrade','disposal')),
 amount_minor INTEGER NOT NULL, document_id TEXT REFERENCES documents(id), source_record_id TEXT REFERENCES source_records(id)
);
CREATE TABLE IF NOT EXISTS bank_statement_lines(
 id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id), effective_date TEXT NOT NULL,
 amount_minor INTEGER NOT NULL, reference TEXT NOT NULL, source_record_id TEXT REFERENCES source_records(id)
);
CREATE TABLE IF NOT EXISTS reconciliations(
 id TEXT PRIMARY KEY, statement_line_id TEXT NOT NULL UNIQUE REFERENCES bank_statement_lines(id),
 journal_line_id TEXT NOT NULL UNIQUE REFERENCES journal_lines(id), actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS period_reconciliations(
 id TEXT PRIMARY KEY, batch_id TEXT NOT NULL REFERENCES import_batches(id), period_start TEXT NOT NULL,
 period_end TEXT NOT NULL, control_type TEXT NOT NULL, expected_json TEXT NOT NULL, actual_json TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('pending','matched','difference'))
);
