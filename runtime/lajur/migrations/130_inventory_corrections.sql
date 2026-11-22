CREATE TABLE IF NOT EXISTS inventory_corrections(
 id TEXT PRIMARY KEY,
 original_operation_id TEXT NOT NULL UNIQUE REFERENCES inventory_operations(id),
 mode TEXT NOT NULL CHECK(mode IN ('replace','void','compensate')),
 effective_date TEXT NOT NULL,
 reason TEXT NOT NULL,
 reversal_operation_id TEXT UNIQUE REFERENCES inventory_operations(id),
 replacement_operation_id TEXT UNIQUE REFERENCES inventory_operations(id),
 original_snapshot_json TEXT NOT NULL,
 before_snapshot_json TEXT NOT NULL,
 after_snapshot_json TEXT NOT NULL,
 policy TEXT NOT NULL CHECK(policy IN ('latest_exact_reverse_replace','current_period_no_restatement')),
 created_by TEXT NOT NULL REFERENCES users(id),
 created_at TEXT NOT NULL,
 CHECK((mode='replace' AND reversal_operation_id IS NOT NULL AND replacement_operation_id IS NOT NULL)
 OR (mode='void' AND reversal_operation_id IS NOT NULL AND replacement_operation_id IS NULL)
 OR (mode='compensate' AND reversal_operation_id IS NULL AND replacement_operation_id IS NOT NULL))
);
CREATE TRIGGER IF NOT EXISTS inventory_correction_no_update BEFORE UPDATE ON inventory_corrections
BEGIN SELECT RAISE(ABORT,'Koreksi stok immutable; koreksi operasi pengganti bila diperlukan'); END;
CREATE TRIGGER IF NOT EXISTS inventory_correction_no_delete BEFORE DELETE ON inventory_corrections
BEGIN SELECT RAISE(ABORT,'Histori koreksi stok tidak dapat dihapus'); END;
