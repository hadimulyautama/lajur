CREATE TABLE IF NOT EXISTS period_openings(
 id TEXT PRIMARY KEY, balance_date TEXT NOT NULL, conversion_date TEXT NOT NULL,
 document_id TEXT NOT NULL UNIQUE REFERENCES documents(id), authority TEXT NOT NULL CHECK(authority='opening_balances'),
 actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL, UNIQUE(authority)
);
CREATE TRIGGER IF NOT EXISTS period_openings_no_update BEFORE UPDATE ON period_openings
BEGIN SELECT RAISE(ABORT,'Saldo pembukaan immutable'); END;
CREATE TRIGGER IF NOT EXISTS period_openings_no_delete BEFORE DELETE ON period_openings
BEGIN SELECT RAISE(ABORT,'Saldo pembukaan tidak dihapus'); END;
CREATE TABLE IF NOT EXISTS period_comparative_sets(
 id TEXT PRIMARY KEY, period_end TEXT NOT NULL, revision INTEGER NOT NULL,
 complete INTEGER NOT NULL CHECK(complete IN (0,1)), description TEXT NOT NULL,
 actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL, UNIQUE(period_end,revision)
);
CREATE TABLE IF NOT EXISTS period_comparative_lines(
 snapshot_id TEXT NOT NULL REFERENCES period_comparative_sets(id), account_id TEXT NOT NULL REFERENCES accounts(id),
 debit_minor INTEGER NOT NULL CHECK(debit_minor>=0), credit_minor INTEGER NOT NULL CHECK(credit_minor>=0),
 PRIMARY KEY(snapshot_id,account_id), CHECK(debit_minor=0 OR credit_minor=0)
);
CREATE TRIGGER IF NOT EXISTS period_comparative_sets_no_update BEFORE UPDATE ON period_comparative_sets
BEGIN SELECT RAISE(ABORT,'Snapshot pembanding immutable'); END;
CREATE TRIGGER IF NOT EXISTS period_comparative_sets_no_delete BEFORE DELETE ON period_comparative_sets
BEGIN SELECT RAISE(ABORT,'Snapshot pembanding tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS period_comparative_lines_no_update BEFORE UPDATE ON period_comparative_lines
BEGIN SELECT RAISE(ABORT,'Baris pembanding immutable'); END;
CREATE TRIGGER IF NOT EXISTS period_comparative_lines_no_delete BEFORE DELETE ON period_comparative_lines
BEGIN SELECT RAISE(ABORT,'Baris pembanding tidak dihapus'); END;
CREATE TABLE IF NOT EXISTS period_closings(
 id TEXT PRIMARY KEY, period_start TEXT NOT NULL, period_end TEXT NOT NULL,
 retained_account_id TEXT NOT NULL REFERENCES accounts(id), profit_minor INTEGER NOT NULL,
 closing_document_id TEXT UNIQUE REFERENCES documents(id), previous_lock_date TEXT, effective_lock_date TEXT NOT NULL,
 snapshot_json TEXT NOT NULL, description TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('closed','reopened')),
 actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_period_close ON period_closings(period_end) WHERE status='closed';
CREATE TABLE IF NOT EXISTS period_reopenings(
 id TEXT PRIMARY KEY, closing_id TEXT NOT NULL UNIQUE REFERENCES period_closings(id),
 document_id TEXT UNIQUE REFERENCES documents(id), effective_date TEXT NOT NULL,
 reason TEXT NOT NULL, restored_lock_date TEXT, actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS period_closings_no_financial_rewrite BEFORE UPDATE ON period_closings
WHEN OLD.id IS NOT NEW.id OR OLD.period_start IS NOT NEW.period_start OR OLD.period_end IS NOT NEW.period_end
 OR OLD.retained_account_id IS NOT NEW.retained_account_id OR OLD.profit_minor IS NOT NEW.profit_minor
 OR OLD.closing_document_id IS NOT NEW.closing_document_id OR OLD.previous_lock_date IS NOT NEW.previous_lock_date
 OR OLD.effective_lock_date IS NOT NEW.effective_lock_date OR OLD.snapshot_json IS NOT NEW.snapshot_json
 OR OLD.description IS NOT NEW.description OR OLD.actor_id IS NOT NEW.actor_id OR OLD.created_at IS NOT NEW.created_at
 OR NOT(OLD.status='closed' AND NEW.status='reopened' AND EXISTS(SELECT 1 FROM period_reopenings WHERE closing_id=OLD.id))
BEGIN SELECT RAISE(ABORT,'Snapshot tutup buku immutable'); END;
CREATE TRIGGER IF NOT EXISTS period_closings_no_delete BEFORE DELETE ON period_closings
BEGIN SELECT RAISE(ABORT,'Tutup buku tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS period_reopenings_no_update BEFORE UPDATE ON period_reopenings
BEGIN SELECT RAISE(ABORT,'Riwayat buka kembali immutable'); END;
CREATE TRIGGER IF NOT EXISTS period_reopenings_no_delete BEFORE DELETE ON period_reopenings
BEGIN SELECT RAISE(ABORT,'Riwayat buka kembali tidak dihapus'); END;
