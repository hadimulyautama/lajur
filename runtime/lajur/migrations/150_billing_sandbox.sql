CREATE TABLE IF NOT EXISTS billing_sandbox_versions(
 id TEXT PRIMARY KEY, revision INTEGER NOT NULL UNIQUE CHECK(revision>0),
 plan_label TEXT NOT NULL, monthly_minor INTEGER NOT NULL CHECK(monthly_minor>=0 AND monthly_minor<=100000000000000),
 currency TEXT NOT NULL CHECK(currency='IDR'), billing_day INTEGER NOT NULL CHECK(billing_day BETWEEN 1 AND 28),
 due_days INTEGER NOT NULL CHECK(due_days BETWEEN 0 AND 60), start_month TEXT NOT NULL,
 preview_enabled INTEGER NOT NULL CHECK(preview_enabled IN (0,1)),
 actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS billing_sandbox_settings(
 id INTEGER PRIMARY KEY CHECK(id=1), version_id TEXT NOT NULL UNIQUE REFERENCES billing_sandbox_versions(id),
 revision INTEGER NOT NULL CHECK(revision>0)
);
CREATE TABLE IF NOT EXISTS billing_sandbox_previews(
 id TEXT PRIMARY KEY, number TEXT NOT NULL UNIQUE, config_version_id TEXT NOT NULL REFERENCES billing_sandbox_versions(id),
 period_month TEXT NOT NULL, period_start TEXT NOT NULL, period_end TEXT NOT NULL,
 invoice_date TEXT NOT NULL, due_date TEXT NOT NULL, description TEXT NOT NULL,
 total_minor INTEGER NOT NULL CHECK(total_minor>=0 AND total_minor<=100000000000000),
 request_sha256 TEXT NOT NULL, actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL,
 UNIQUE(period_month,config_version_id)
);
CREATE TABLE IF NOT EXISTS billing_sandbox_payments(
 id TEXT PRIMARY KEY, preview_id TEXT NOT NULL REFERENCES billing_sandbox_previews(id),
 effective_date TEXT NOT NULL, amount_minor INTEGER NOT NULL CHECK(amount_minor>0),
 description TEXT NOT NULL, actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS billing_sandbox_payment_reversals(
 payment_id TEXT PRIMARY KEY REFERENCES billing_sandbox_payments(id), preview_id TEXT NOT NULL REFERENCES billing_sandbox_previews(id),
 effective_date TEXT NOT NULL, reason TEXT NOT NULL, actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS billing_sandbox_voids(
 preview_id TEXT PRIMARY KEY REFERENCES billing_sandbox_previews(id), effective_date TEXT NOT NULL,
 reason TEXT NOT NULL, actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS billing_version_no_update BEFORE UPDATE ON billing_sandbox_versions BEGIN SELECT RAISE(ABORT,'Versi billing sandbox immutable'); END;
CREATE TRIGGER IF NOT EXISTS billing_version_no_delete BEFORE DELETE ON billing_sandbox_versions BEGIN SELECT RAISE(ABORT,'Histori billing sandbox tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS billing_preview_no_update BEFORE UPDATE ON billing_sandbox_previews BEGIN SELECT RAISE(ABORT,'Pratinjau billing immutable'); END;
CREATE TRIGGER IF NOT EXISTS billing_preview_no_delete BEFORE DELETE ON billing_sandbox_previews BEGIN SELECT RAISE(ABORT,'Pratinjau billing tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS billing_payment_no_update BEFORE UPDATE ON billing_sandbox_payments BEGIN SELECT RAISE(ABORT,'Pembayaran SIMULASI immutable'); END;
CREATE TRIGGER IF NOT EXISTS billing_payment_no_delete BEFORE DELETE ON billing_sandbox_payments BEGIN SELECT RAISE(ABORT,'Histori pembayaran SIMULASI tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS billing_payment_reversal_no_update BEFORE UPDATE ON billing_sandbox_payment_reversals BEGIN SELECT RAISE(ABORT,'Pembalik SIMULASI immutable'); END;
CREATE TRIGGER IF NOT EXISTS billing_payment_reversal_no_delete BEFORE DELETE ON billing_sandbox_payment_reversals BEGIN SELECT RAISE(ABORT,'Histori pembalik SIMULASI tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS billing_void_no_update BEFORE UPDATE ON billing_sandbox_voids BEGIN SELECT RAISE(ABORT,'Pembatalan SIMULASI immutable'); END;
CREATE TRIGGER IF NOT EXISTS billing_void_no_delete BEFORE DELETE ON billing_sandbox_voids BEGIN SELECT RAISE(ABORT,'Pembatalan SIMULASI tidak dapat dihapus'); END;
