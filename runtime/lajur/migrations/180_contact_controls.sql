CREATE TABLE IF NOT EXISTS contact_control_mappings(
 contact_id TEXT PRIMARY KEY REFERENCES contacts(id), revision INTEGER NOT NULL CHECK(revision>0),
 receivable_account_id TEXT REFERENCES accounts(id), payable_account_id TEXT REFERENCES accounts(id),
 updated_by TEXT NOT NULL REFERENCES users(id), updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS contact_control_versions(
 id TEXT PRIMARY KEY, contact_id TEXT NOT NULL REFERENCES contacts(id), revision INTEGER NOT NULL,
 receivable_account_id TEXT REFERENCES accounts(id), payable_account_id TEXT REFERENCES accounts(id),
 actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL, UNIQUE(contact_id,revision)
);
CREATE TABLE IF NOT EXISTS contact_control_accounts(
 account_id TEXT PRIMARY KEY REFERENCES accounts(id), side TEXT NOT NULL CHECK(side IN ('sale','purchase')),
 created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trade_control_entries(
 id TEXT PRIMARY KEY, trade_document_id TEXT NOT NULL REFERENCES trade_documents(id),
 account_id TEXT NOT NULL REFERENCES accounts(id), role TEXT NOT NULL,
 signed_minor INTEGER NOT NULL CHECK(typeof(signed_minor)='integer' AND signed_minor<>0),
 source_trade_id TEXT REFERENCES trade_documents(id), mapping_revision INTEGER NOT NULL CHECK(mapping_revision>=0),
 created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS contact_control_versions_no_update BEFORE UPDATE ON contact_control_versions
BEGIN SELECT RAISE(ABORT,'Versi kontrol kontak immutable'); END;
CREATE TRIGGER IF NOT EXISTS contact_control_versions_no_delete BEFORE DELETE ON contact_control_versions
BEGIN SELECT RAISE(ABORT,'Versi kontrol kontak immutable'); END;
CREATE TRIGGER IF NOT EXISTS contact_control_accounts_no_update BEFORE UPDATE ON contact_control_accounts
BEGIN SELECT RAISE(ABORT,'Riwayat akun kontrol immutable'); END;
CREATE TRIGGER IF NOT EXISTS contact_control_accounts_no_delete BEFORE DELETE ON contact_control_accounts
BEGIN SELECT RAISE(ABORT,'Riwayat akun kontrol immutable'); END;
CREATE TRIGGER IF NOT EXISTS trade_control_entries_no_update BEFORE UPDATE ON trade_control_entries
BEGIN SELECT RAISE(ABORT,'Snapshot kontrol transaksi immutable'); END;
CREATE TRIGGER IF NOT EXISTS trade_control_entries_no_delete BEFORE DELETE ON trade_control_entries
BEGIN SELECT RAISE(ABORT,'Snapshot kontrol transaksi immutable'); END;
