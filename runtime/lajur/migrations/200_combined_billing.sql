CREATE TABLE IF NOT EXISTS billing_groups(
 id TEXT PRIMARY KEY,
 side TEXT NOT NULL CHECK(side IN ('sale','purchase')),
 number TEXT NOT NULL UNIQUE,
 effective_date TEXT NOT NULL,
 due_date TEXT NOT NULL,
 contact_id TEXT NOT NULL REFERENCES contacts(id),
 description TEXT NOT NULL,
 snapshot_json TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id),
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS billing_group_invoices(
 group_id TEXT NOT NULL REFERENCES billing_groups(id),
 invoice_id TEXT NOT NULL REFERENCES trade_documents(id),
 sequence INTEGER NOT NULL CHECK(sequence>0),
 original_total_minor INTEGER NOT NULL CHECK(original_total_minor>0),
 original_open_minor INTEGER NOT NULL CHECK(original_open_minor>0),
 snapshot_json TEXT NOT NULL,
 PRIMARY KEY(group_id,invoice_id),
 UNIQUE(group_id,sequence)
);
CREATE TABLE IF NOT EXISTS billing_group_receipts(
 group_id TEXT NOT NULL REFERENCES billing_groups(id),
 payment_id TEXT NOT NULL UNIQUE REFERENCES trade_documents(id),
 PRIMARY KEY(group_id,payment_id)
);
CREATE TABLE IF NOT EXISTS billing_group_voids(
 group_id TEXT PRIMARY KEY REFERENCES billing_groups(id),
 effective_date TEXT NOT NULL,
 reason TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id),
 created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS billing_group_date ON billing_groups(side,effective_date DESC,id);
CREATE TRIGGER IF NOT EXISTS billing_group_no_update BEFORE UPDATE ON billing_groups BEGIN SELECT RAISE(ABORT,'Tagihan konsolidasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS billing_group_no_delete BEFORE DELETE ON billing_groups BEGIN SELECT RAISE(ABORT,'Tagihan konsolidasi tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS billing_group_invoice_no_update BEFORE UPDATE ON billing_group_invoices BEGIN SELECT RAISE(ABORT,'Snapshot invoice asal immutable'); END;
CREATE TRIGGER IF NOT EXISTS billing_group_invoice_no_delete BEFORE DELETE ON billing_group_invoices BEGIN SELECT RAISE(ABORT,'Relasi invoice asal tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS billing_group_receipt_no_update BEFORE UPDATE ON billing_group_receipts BEGIN SELECT RAISE(ABORT,'Relasi pembayaran immutable'); END;
CREATE TRIGGER IF NOT EXISTS billing_group_receipt_no_delete BEFORE DELETE ON billing_group_receipts BEGIN SELECT RAISE(ABORT,'Relasi pembayaran tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS billing_group_void_no_update BEFORE UPDATE ON billing_group_voids BEGIN SELECT RAISE(ABORT,'Pembatalan konsolidasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS billing_group_void_no_delete BEFORE DELETE ON billing_group_voids BEGIN SELECT RAISE(ABORT,'Histori pembatalan konsolidasi tidak dihapus'); END;
