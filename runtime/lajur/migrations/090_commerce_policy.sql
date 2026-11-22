CREATE TABLE IF NOT EXISTS commerce_document_policies(
 trade_document_id TEXT PRIMARY KEY REFERENCES trade_documents(id), snapshot_json TEXT NOT NULL,
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS commerce_line_policies(
 line_id TEXT PRIMARY KEY REFERENCES trade_lines(id), snapshot_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS commission_accruals(
 id TEXT PRIMARY KEY, trade_document_id TEXT NOT NULL UNIQUE REFERENCES trade_documents(id),
 configuration_id TEXT NOT NULL REFERENCES configuration_records(id), beneficiary_contact_id TEXT NOT NULL REFERENCES contacts(id),
 base_minor INTEGER NOT NULL CHECK(typeof(base_minor)='integer' AND base_minor>=0),
 amount_minor INTEGER NOT NULL CHECK(typeof(amount_minor)='integer' AND amount_minor>=0),
 expense_account_id TEXT NOT NULL REFERENCES accounts(id), liability_account_id TEXT NOT NULL REFERENCES accounts(id),
 document_id TEXT NOT NULL REFERENCES documents(id), snapshot_json TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS commission_adjustments(
 id TEXT PRIMARY KEY, accrual_id TEXT NOT NULL REFERENCES commission_accruals(id),
 return_trade_id TEXT NOT NULL UNIQUE REFERENCES trade_documents(id),
 amount_minor INTEGER NOT NULL CHECK(typeof(amount_minor)='integer' AND amount_minor>=0),
 base_minor INTEGER NOT NULL CHECK(typeof(base_minor)='integer'), document_id TEXT NOT NULL REFERENCES documents(id),
 effective_date TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS commission_payments(
 id TEXT PRIMARY KEY, accrual_id TEXT NOT NULL REFERENCES commission_accruals(id),
 direction TEXT NOT NULL CHECK(direction IN ('pay','refund')), effective_date TEXT NOT NULL,
 amount_minor INTEGER NOT NULL CHECK(typeof(amount_minor)='integer' AND amount_minor>0),
 bank_account_id TEXT NOT NULL REFERENCES accounts(id), document_id TEXT NOT NULL UNIQUE REFERENCES documents(id),
 description TEXT NOT NULL, created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS commission_payment_reversals(
 id TEXT PRIMARY KEY, payment_id TEXT NOT NULL UNIQUE REFERENCES commission_payments(id),
 document_id TEXT NOT NULL UNIQUE REFERENCES documents(id), effective_date TEXT NOT NULL,
 reason TEXT NOT NULL, created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS product_variant_groups(
 id TEXT PRIMARY KEY, parent_product_id TEXT NOT NULL REFERENCES products(id),
 definitions_json TEXT NOT NULL, fingerprint TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL,
 UNIQUE(parent_product_id,fingerprint)
);
CREATE TABLE IF NOT EXISTS product_variant_products(
 product_id TEXT PRIMARY KEY REFERENCES products(id), parent_product_id TEXT NOT NULL REFERENCES products(id),
 combination_key TEXT NOT NULL, option_snapshot_json TEXT NOT NULL,
 created_at TEXT NOT NULL, UNIQUE(parent_product_id,combination_key)
);
CREATE TABLE IF NOT EXISTS product_variant_members(
 group_id TEXT NOT NULL REFERENCES product_variant_groups(id), product_id TEXT NOT NULL REFERENCES product_variant_products(product_id),
 PRIMARY KEY(group_id,product_id)
);
CREATE TRIGGER IF NOT EXISTS commerce_document_policy_no_update BEFORE UPDATE ON commerce_document_policies BEGIN SELECT RAISE(ABORT,'Kebijakan dokumen immutable'); END;
CREATE TRIGGER IF NOT EXISTS commerce_document_policy_no_delete BEFORE DELETE ON commerce_document_policies BEGIN SELECT RAISE(ABORT,'Kebijakan dokumen immutable'); END;
CREATE TRIGGER IF NOT EXISTS commerce_line_policy_no_update BEFORE UPDATE ON commerce_line_policies BEGIN SELECT RAISE(ABORT,'Kebijakan baris immutable'); END;
CREATE TRIGGER IF NOT EXISTS commerce_line_policy_no_delete BEFORE DELETE ON commerce_line_policies BEGIN SELECT RAISE(ABORT,'Kebijakan baris immutable'); END;
CREATE TRIGGER IF NOT EXISTS commission_accrual_no_update BEFORE UPDATE ON commission_accruals BEGIN SELECT RAISE(ABORT,'Akrual komisi immutable'); END;
CREATE TRIGGER IF NOT EXISTS commission_accrual_no_delete BEFORE DELETE ON commission_accruals BEGIN SELECT RAISE(ABORT,'Akrual komisi immutable'); END;
CREATE TRIGGER IF NOT EXISTS commission_adjustment_no_update BEFORE UPDATE ON commission_adjustments BEGIN SELECT RAISE(ABORT,'Penyesuaian komisi immutable'); END;
CREATE TRIGGER IF NOT EXISTS commission_adjustment_no_delete BEFORE DELETE ON commission_adjustments BEGIN SELECT RAISE(ABORT,'Penyesuaian komisi immutable'); END;
CREATE TRIGGER IF NOT EXISTS commission_payment_no_update BEFORE UPDATE ON commission_payments BEGIN SELECT RAISE(ABORT,'Pembayaran komisi immutable'); END;
CREATE TRIGGER IF NOT EXISTS commission_payment_no_delete BEFORE DELETE ON commission_payments BEGIN SELECT RAISE(ABORT,'Pembayaran komisi immutable'); END;
CREATE TRIGGER IF NOT EXISTS commission_reversal_no_update BEFORE UPDATE ON commission_payment_reversals BEGIN SELECT RAISE(ABORT,'Pembalik pembayaran komisi immutable'); END;
CREATE TRIGGER IF NOT EXISTS commission_reversal_no_delete BEFORE DELETE ON commission_payment_reversals BEGIN SELECT RAISE(ABORT,'Pembalik pembayaran komisi immutable'); END;
CREATE TRIGGER IF NOT EXISTS variant_group_no_update BEFORE UPDATE ON product_variant_groups BEGIN SELECT RAISE(ABORT,'Grup varian berversi immutable'); END;
CREATE TRIGGER IF NOT EXISTS variant_group_no_delete BEFORE DELETE ON product_variant_groups BEGIN SELECT RAISE(ABORT,'Grup varian tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS variant_product_no_update BEFORE UPDATE ON product_variant_products BEGIN SELECT RAISE(ABORT,'Identitas varian immutable'); END;
CREATE TRIGGER IF NOT EXISTS variant_product_no_delete BEFORE DELETE ON product_variant_products BEGIN SELECT RAISE(ABORT,'Identitas varian tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS variant_member_no_update BEFORE UPDATE ON product_variant_members BEGIN SELECT RAISE(ABORT,'Anggota varian immutable'); END;
CREATE TRIGGER IF NOT EXISTS variant_member_no_delete BEFORE DELETE ON product_variant_members BEGIN SELECT RAISE(ABORT,'Anggota varian tidak dihapus'); END;
