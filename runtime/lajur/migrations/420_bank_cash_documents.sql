CREATE TABLE IF NOT EXISTS bank_cash_documents(
 id TEXT PRIMARY KEY,document_id TEXT NOT NULL UNIQUE REFERENCES documents(id),
 number TEXT NOT NULL UNIQUE,direction TEXT NOT NULL CHECK(direction IN ('receive','spend')),
 account_id TEXT NOT NULL REFERENCES accounts(id),
 subtotal_minor INTEGER NOT NULL CHECK(subtotal_minor>0),tax_minor INTEGER NOT NULL CHECK(tax_minor>=0),
 total_minor INTEGER NOT NULL CHECK(total_minor=subtotal_minor+tax_minor),
 reference TEXT NOT NULL DEFAULT '',snapshot_json TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS bank_cash_lines(
 id TEXT PRIMARY KEY,cash_document_id TEXT NOT NULL REFERENCES bank_cash_documents(id),
 position INTEGER NOT NULL CHECK(position>=0),account_id TEXT NOT NULL REFERENCES accounts(id),
 description TEXT NOT NULL,input_minor INTEGER NOT NULL CHECK(input_minor>0),
 net_minor INTEGER NOT NULL CHECK(net_minor>0),tax_minor INTEGER NOT NULL CHECK(tax_minor>=0),
 total_minor INTEGER NOT NULL CHECK(total_minor=net_minor+tax_minor),
 tax_account_id TEXT REFERENCES accounts(id),source_line_id TEXT,snapshot_json TEXT NOT NULL,
 UNIQUE(cash_document_id,position),UNIQUE(cash_document_id,source_line_id),
 CHECK(tax_minor=0 OR tax_account_id IS NOT NULL)
);
CREATE TABLE IF NOT EXISTS bank_cash_sources(
 source_namespace TEXT NOT NULL,source_id TEXT NOT NULL,request_sha256 TEXT NOT NULL,
 cash_document_id TEXT NOT NULL UNIQUE REFERENCES bank_cash_documents(id),
 PRIMARY KEY(source_namespace,source_id)
);
CREATE INDEX IF NOT EXISTS bank_cash_account_date ON bank_cash_documents(account_id,created_at,id);
CREATE TRIGGER IF NOT EXISTS bank_cash_header_no_update BEFORE UPDATE ON bank_cash_documents BEGIN SELECT RAISE(ABORT,'Dokumen kas immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_cash_header_no_delete BEFORE DELETE ON bank_cash_documents BEGIN SELECT RAISE(ABORT,'Dokumen kas immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_cash_line_no_update BEFORE UPDATE ON bank_cash_lines BEGIN SELECT RAISE(ABORT,'Baris kas immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_cash_line_no_delete BEFORE DELETE ON bank_cash_lines BEGIN SELECT RAISE(ABORT,'Baris kas immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_cash_source_no_update BEFORE UPDATE ON bank_cash_sources BEGIN SELECT RAISE(ABORT,'ID sumber kas immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_cash_source_no_delete BEFORE DELETE ON bank_cash_sources BEGIN SELECT RAISE(ABORT,'ID sumber kas immutable'); END;
