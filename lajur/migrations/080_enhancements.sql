CREATE TABLE IF NOT EXISTS report_export_jobs(
 id TEXT PRIMARY KEY, report_id TEXT NOT NULL, title TEXT NOT NULL, format TEXT NOT NULL CHECK(format IN ('csv','xlsx','print')),
 filters_json TEXT NOT NULL, row_count INTEGER NOT NULL CHECK(row_count>=0), content_sha256 TEXT NOT NULL,
 byte_length INTEGER NOT NULL CHECK(byte_length>0), actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS export_job_no_update BEFORE UPDATE ON report_export_jobs BEGIN SELECT RAISE(ABORT,'Riwayat ekspor immutable'); END;
CREATE TRIGGER IF NOT EXISTS export_job_no_delete BEFORE DELETE ON report_export_jobs BEGIN SELECT RAISE(ABORT,'Riwayat ekspor immutable'); END;
CREATE TABLE IF NOT EXISTS trade_shipping(
 trade_document_id TEXT PRIMARY KEY REFERENCES trade_documents(id), expedition_id TEXT REFERENCES configuration_records(id),
 expedition_name TEXT NOT NULL, dispatch_date TEXT NOT NULL, tracking_reference TEXT NOT NULL,
 region TEXT NOT NULL, sales_person TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision>0),
 actor_id TEXT NOT NULL REFERENCES users(id), updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trade_shipping_versions(
 id TEXT PRIMARY KEY, trade_document_id TEXT NOT NULL REFERENCES trade_documents(id), revision INTEGER NOT NULL,
 snapshot_json TEXT NOT NULL, actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL,
 UNIQUE(trade_document_id,revision)
);
CREATE TRIGGER IF NOT EXISTS shipping_version_no_update BEFORE UPDATE ON trade_shipping_versions BEGIN SELECT RAISE(ABORT,'Histori pengiriman immutable'); END;
CREATE TRIGGER IF NOT EXISTS shipping_version_no_delete BEFORE DELETE ON trade_shipping_versions BEGIN SELECT RAISE(ABORT,'Histori pengiriman immutable'); END;
CREATE TABLE IF NOT EXISTS expense_claims(
 id TEXT PRIMARY KEY, number TEXT NOT NULL UNIQUE, kind TEXT NOT NULL CHECK(kind IN ('claim','deferred')),
 contact_id TEXT NOT NULL REFERENCES contacts(id), claim_date TEXT NOT NULL, due_date TEXT NOT NULL,
 description TEXT NOT NULL, amount_minor INTEGER NOT NULL CHECK(amount_minor>0 AND amount_minor<=100000000000000),
 created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS expense_claim_lines(
 id TEXT PRIMARY KEY, claim_id TEXT NOT NULL REFERENCES expense_claims(id), sequence INTEGER NOT NULL,
 expense_account_id TEXT NOT NULL REFERENCES accounts(id), description TEXT NOT NULL,
 amount_minor INTEGER NOT NULL CHECK(amount_minor>0), UNIQUE(claim_id,sequence)
);
CREATE TABLE IF NOT EXISTS expense_claim_approvals(
 claim_id TEXT PRIMARY KEY REFERENCES expense_claims(id), document_id TEXT NOT NULL UNIQUE REFERENCES documents(id),
 liability_account_id TEXT NOT NULL REFERENCES accounts(id), effective_date TEXT NOT NULL,
 actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS expense_claim_rejections(
 claim_id TEXT PRIMARY KEY REFERENCES expense_claims(id), effective_date TEXT NOT NULL, reason TEXT NOT NULL,
 actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS expense_claim_payments(
 id TEXT PRIMARY KEY, claim_id TEXT NOT NULL REFERENCES expense_claims(id), document_id TEXT NOT NULL UNIQUE REFERENCES documents(id),
 effective_date TEXT NOT NULL, amount_minor INTEGER NOT NULL CHECK(amount_minor>0), bank_account_id TEXT NOT NULL REFERENCES accounts(id),
 actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS expense_claim_reversals(
 id TEXT PRIMARY KEY, claim_id TEXT NOT NULL REFERENCES expense_claims(id), payment_id TEXT UNIQUE REFERENCES expense_claim_payments(id),
 source_document_id TEXT NOT NULL UNIQUE REFERENCES documents(id), document_id TEXT NOT NULL UNIQUE REFERENCES documents(id),
 effective_date TEXT NOT NULL, reason TEXT NOT NULL, actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS claim_no_update BEFORE UPDATE ON expense_claims BEGIN SELECT RAISE(ABORT,'Klaim tersimpan immutable'); END;
CREATE TRIGGER IF NOT EXISTS claim_no_delete BEFORE DELETE ON expense_claims BEGIN SELECT RAISE(ABORT,'Histori klaim tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS claim_line_no_update BEFORE UPDATE ON expense_claim_lines BEGIN SELECT RAISE(ABORT,'Baris klaim immutable'); END;
CREATE TRIGGER IF NOT EXISTS claim_line_no_delete BEFORE DELETE ON expense_claim_lines BEGIN SELECT RAISE(ABORT,'Baris klaim immutable'); END;
CREATE TRIGGER IF NOT EXISTS claim_line_no_insert_after_post BEFORE INSERT ON expense_claim_lines
WHEN EXISTS(SELECT 1 FROM expense_claim_approvals WHERE claim_id=NEW.claim_id) OR EXISTS(SELECT 1 FROM expense_claim_rejections WHERE claim_id=NEW.claim_id)
BEGIN SELECT RAISE(ABORT,'Baris klaim yang sudah diproses tidak dapat ditambah'); END;
CREATE TRIGGER IF NOT EXISTS claim_approval_no_update BEFORE UPDATE ON expense_claim_approvals BEGIN SELECT RAISE(ABORT,'Persetujuan klaim immutable'); END;
CREATE TRIGGER IF NOT EXISTS claim_approval_no_delete BEFORE DELETE ON expense_claim_approvals BEGIN SELECT RAISE(ABORT,'Histori persetujuan immutable'); END;
CREATE TRIGGER IF NOT EXISTS claim_payment_no_update BEFORE UPDATE ON expense_claim_payments BEGIN SELECT RAISE(ABORT,'Alokasi pembayaran klaim immutable'); END;
CREATE TRIGGER IF NOT EXISTS claim_payment_no_delete BEFORE DELETE ON expense_claim_payments BEGIN SELECT RAISE(ABORT,'Histori pembayaran immutable'); END;
CREATE TRIGGER IF NOT EXISTS claim_rejection_no_update BEFORE UPDATE ON expense_claim_rejections BEGIN SELECT RAISE(ABORT,'Penolakan klaim immutable'); END;
CREATE TRIGGER IF NOT EXISTS claim_rejection_no_delete BEFORE DELETE ON expense_claim_rejections BEGIN SELECT RAISE(ABORT,'Histori penolakan immutable'); END;
CREATE TRIGGER IF NOT EXISTS claim_reversal_no_update BEFORE UPDATE ON expense_claim_reversals BEGIN SELECT RAISE(ABORT,'Pembalik klaim immutable'); END;
CREATE TRIGGER IF NOT EXISTS claim_reversal_no_delete BEFORE DELETE ON expense_claim_reversals BEGIN SELECT RAISE(ABORT,'Histori pembalik immutable'); END;
CREATE TRIGGER IF NOT EXISTS claim_managed_document_void BEFORE UPDATE OF status ON documents
WHEN OLD.status='posted' AND NEW.status='void'
 AND (EXISTS(SELECT 1 FROM expense_claim_approvals WHERE document_id=OLD.id) OR EXISTS(SELECT 1 FROM expense_claim_payments WHERE document_id=OLD.id))
 AND NOT EXISTS(SELECT 1 FROM expense_claim_reversals WHERE source_document_id=OLD.id AND document_id=NEW.reversed_by)
BEGIN SELECT RAISE(ABORT,'Gunakan workflow pembalik klaim/biaya'); END;
CREATE TABLE IF NOT EXISTS warehouse_quotas(
 product_id TEXT NOT NULL REFERENCES inventory_items(product_id), warehouse_id TEXT NOT NULL REFERENCES inventory_warehouses(id),
 minimum_milli INTEGER NOT NULL CHECK(minimum_milli>=0), maximum_milli INTEGER CHECK(maximum_milli>=minimum_milli),
 effective_date TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision>0), actor_id TEXT NOT NULL REFERENCES users(id),
 updated_at TEXT NOT NULL, PRIMARY KEY(product_id,warehouse_id)
);
CREATE TABLE IF NOT EXISTS warehouse_quota_versions(
 id TEXT PRIMARY KEY, product_id TEXT NOT NULL REFERENCES inventory_items(product_id), warehouse_id TEXT NOT NULL REFERENCES inventory_warehouses(id),
 revision INTEGER NOT NULL CHECK(revision>0), effective_date TEXT NOT NULL,
 minimum_milli INTEGER NOT NULL CHECK(minimum_milli>=0), maximum_milli INTEGER CHECK(maximum_milli>=minimum_milli),
 actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL, UNIQUE(product_id,warehouse_id,revision)
);
CREATE TRIGGER IF NOT EXISTS quota_version_no_update BEFORE UPDATE ON warehouse_quota_versions BEGIN SELECT RAISE(ABORT,'Histori kuota immutable'); END;
CREATE TRIGGER IF NOT EXISTS quota_version_no_delete BEFORE DELETE ON warehouse_quota_versions BEGIN SELECT RAISE(ABORT,'Histori kuota immutable'); END;
