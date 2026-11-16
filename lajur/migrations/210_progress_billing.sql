CREATE TABLE IF NOT EXISTS progress_contracts(
 id TEXT PRIMARY KEY, number TEXT NOT NULL UNIQUE,
 effective_date TEXT NOT NULL, contact_id TEXT NOT NULL REFERENCES contacts(id),
 product_id TEXT NOT NULL REFERENCES products(id), net_minor INTEGER NOT NULL CHECK(net_minor>0),
 tax_basis_points INTEGER NOT NULL CHECK(tax_basis_points>=0 AND tax_basis_points<=10000),
 description TEXT NOT NULL, snapshot_json TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS progress_stages(
 id TEXT PRIMARY KEY, contract_id TEXT NOT NULL REFERENCES progress_contracts(id),
 sequence INTEGER NOT NULL CHECK(sequence>0), kind TEXT NOT NULL CHECK(kind IN ('dp','progress','final')),
 amount_minor INTEGER NOT NULL CHECK(amount_minor>0), due_date TEXT NOT NULL,
 description TEXT NOT NULL, created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL,
 UNIQUE(contract_id,sequence)
);
CREATE TABLE IF NOT EXISTS progress_stage_voids(
 stage_id TEXT PRIMARY KEY REFERENCES progress_stages(id), effective_date TEXT NOT NULL,
 reason TEXT NOT NULL, created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS progress_issues(
 stage_id TEXT PRIMARY KEY REFERENCES progress_stages(id),
 invoice_id TEXT NOT NULL UNIQUE REFERENCES trade_documents(id)
);
CREATE TABLE IF NOT EXISTS progress_advances(
 stage_id TEXT NOT NULL REFERENCES progress_stages(id),
 advance_id TEXT NOT NULL UNIQUE REFERENCES trade_documents(id), PRIMARY KEY(stage_id,advance_id)
);
CREATE TABLE IF NOT EXISTS trade_advance_refunds(
 advance_id TEXT NOT NULL REFERENCES trade_documents(id),
 refund_id TEXT PRIMARY KEY REFERENCES trade_documents(id), amount_minor INTEGER NOT NULL CHECK(amount_minor>0)
);
CREATE INDEX IF NOT EXISTS progress_contract_date ON progress_contracts(effective_date DESC,id);
CREATE TRIGGER IF NOT EXISTS progress_contract_no_update BEFORE UPDATE ON progress_contracts BEGIN SELECT RAISE(ABORT,'Kontrak immutable'); END;
CREATE TRIGGER IF NOT EXISTS progress_contract_no_delete BEFORE DELETE ON progress_contracts BEGIN SELECT RAISE(ABORT,'Kontrak tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS progress_stage_no_update BEFORE UPDATE ON progress_stages BEGIN SELECT RAISE(ABORT,'Tahap immutable'); END;
CREATE TRIGGER IF NOT EXISTS progress_stage_no_delete BEFORE DELETE ON progress_stages BEGIN SELECT RAISE(ABORT,'Tahap tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS progress_void_no_update BEFORE UPDATE ON progress_stage_voids BEGIN SELECT RAISE(ABORT,'Pembatalan immutable'); END;
CREATE TRIGGER IF NOT EXISTS progress_void_no_delete BEFORE DELETE ON progress_stage_voids BEGIN SELECT RAISE(ABORT,'Pembatalan tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS progress_issue_no_update BEFORE UPDATE ON progress_issues BEGIN SELECT RAISE(ABORT,'Invoice tahap immutable'); END;
CREATE TRIGGER IF NOT EXISTS progress_issue_no_delete BEFORE DELETE ON progress_issues BEGIN SELECT RAISE(ABORT,'Invoice tahap tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS progress_advance_no_update BEFORE UPDATE ON progress_advances BEGIN SELECT RAISE(ABORT,'DP tahap immutable'); END;
CREATE TRIGGER IF NOT EXISTS progress_advance_no_delete BEFORE DELETE ON progress_advances BEGIN SELECT RAISE(ABORT,'DP tahap tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS advance_refund_no_update BEFORE UPDATE ON trade_advance_refunds BEGIN SELECT RAISE(ABORT,'Refund DP immutable'); END;
CREATE TRIGGER IF NOT EXISTS advance_refund_no_delete BEFORE DELETE ON trade_advance_refunds BEGIN SELECT RAISE(ABORT,'Refund DP tidak dihapus'); END;
