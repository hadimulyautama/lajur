CREATE TABLE IF NOT EXISTS inventory_adjustment_batches(
 id TEXT PRIMARY KEY,number TEXT NOT NULL UNIQUE,warehouse_id TEXT NOT NULL REFERENCES inventory_warehouses(id),
 effective_date TEXT NOT NULL,description TEXT NOT NULL,metadata_json TEXT NOT NULL,company_snapshot_json TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inventory_adjustment_batch_lines(
 operation_id TEXT PRIMARY KEY REFERENCES inventory_operations(id),batch_id TEXT NOT NULL REFERENCES inventory_adjustment_batches(id),
 sequence INTEGER NOT NULL CHECK(sequence>0 AND typeof(sequence)='integer'),input_quantity TEXT NOT NULL,input_unit TEXT NOT NULL,
 conversion_snapshot_json TEXT NOT NULL,UNIQUE(batch_id,sequence)
);
CREATE TABLE IF NOT EXISTS inventory_adjustment_batch_corrections(
 id TEXT PRIMARY KEY,batch_id TEXT NOT NULL UNIQUE REFERENCES inventory_adjustment_batches(id),
 mode TEXT NOT NULL CHECK(mode IN('replace','void','compensate')),replacement_batch_id TEXT REFERENCES inventory_adjustment_batches(id),
 effective_date TEXT NOT NULL,reason TEXT NOT NULL,before_snapshot_json TEXT NOT NULL,after_snapshot_json TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inventory_adjustment_batch_reversals(
 correction_id TEXT NOT NULL REFERENCES inventory_adjustment_batch_corrections(id),
 operation_id TEXT PRIMARY KEY REFERENCES inventory_operations(id)
);
CREATE TRIGGER IF NOT EXISTS adjustment_batch_no_update BEFORE UPDATE ON inventory_adjustment_batches BEGIN SELECT RAISE(ABORT,'Adjustment batch immutable'); END;
CREATE TRIGGER IF NOT EXISTS adjustment_batch_no_delete BEFORE DELETE ON inventory_adjustment_batches BEGIN SELECT RAISE(ABORT,'Adjustment batch immutable'); END;
CREATE TRIGGER IF NOT EXISTS adjustment_batch_line_no_update BEFORE UPDATE ON inventory_adjustment_batch_lines BEGIN SELECT RAISE(ABORT,'Adjustment batch line immutable'); END;
CREATE TRIGGER IF NOT EXISTS adjustment_batch_line_no_delete BEFORE DELETE ON inventory_adjustment_batch_lines BEGIN SELECT RAISE(ABORT,'Adjustment batch line immutable'); END;
CREATE TRIGGER IF NOT EXISTS adjustment_batch_correction_no_update BEFORE UPDATE ON inventory_adjustment_batch_corrections BEGIN SELECT RAISE(ABORT,'Adjustment batch correction immutable'); END;
CREATE TRIGGER IF NOT EXISTS adjustment_batch_correction_no_delete BEFORE DELETE ON inventory_adjustment_batch_corrections BEGIN SELECT RAISE(ABORT,'Adjustment batch correction immutable'); END;
CREATE TRIGGER IF NOT EXISTS adjustment_batch_reversal_no_update BEFORE UPDATE ON inventory_adjustment_batch_reversals BEGIN SELECT RAISE(ABORT,'Adjustment batch reversal immutable'); END;
CREATE TRIGGER IF NOT EXISTS adjustment_batch_reversal_no_delete BEFORE DELETE ON inventory_adjustment_batch_reversals BEGIN SELECT RAISE(ABORT,'Adjustment batch reversal immutable'); END;
