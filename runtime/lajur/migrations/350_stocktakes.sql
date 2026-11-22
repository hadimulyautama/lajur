CREATE TABLE IF NOT EXISTS inventory_stocktakes(
 id TEXT PRIMARY KEY,number TEXT NOT NULL UNIQUE,warehouse_id TEXT NOT NULL REFERENCES inventory_warehouses(id),
 effective_date TEXT NOT NULL,description TEXT NOT NULL,previous_stocktake_id TEXT REFERENCES inventory_stocktakes(id),
 batch_id TEXT UNIQUE REFERENCES inventory_adjustment_batches(id),metadata_json TEXT NOT NULL,company_snapshot_json TEXT NOT NULL,
 state_before_json TEXT NOT NULL,responsible_user_id TEXT REFERENCES users(id),performed_by_user_id TEXT REFERENCES users(id),created_by TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inventory_stocktake_lines(
 stocktake_id TEXT NOT NULL REFERENCES inventory_stocktakes(id),sequence INTEGER NOT NULL CHECK(sequence>0 AND typeof(sequence)='integer'),
 product_id TEXT NOT NULL REFERENCES products(id),recorded_quantity_milli INTEGER NOT NULL CHECK(recorded_quantity_milli>=0 AND typeof(recorded_quantity_milli)='integer'),
 actual_quantity_milli INTEGER NOT NULL CHECK(actual_quantity_milli>=0 AND typeof(actual_quantity_milli)='integer'),recorded_value_minor INTEGER NOT NULL CHECK(recorded_value_minor>=0 AND typeof(recorded_value_minor)='integer'),
 delta_milli INTEGER NOT NULL CHECK(delta_milli=actual_quantity_milli-recorded_quantity_milli),value_delta_minor INTEGER NOT NULL CHECK(typeof(value_delta_minor)='integer'),
 input_quantity TEXT NOT NULL,input_unit TEXT NOT NULL,conversion_snapshot_json TEXT NOT NULL,product_snapshot_json TEXT NOT NULL,
 operation_id TEXT UNIQUE REFERENCES inventory_operations(id),PRIMARY KEY(stocktake_id,sequence),UNIQUE(stocktake_id,product_id),
 CHECK((delta_milli=0 AND operation_id IS NULL) OR(delta_milli<>0 AND operation_id IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS stocktake_proofs(
 upload_id TEXT PRIMARY KEY REFERENCES adjustment_uploads(id),stocktake_id TEXT NOT NULL REFERENCES inventory_stocktakes(id),created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS stocktake_no_update BEFORE UPDATE ON inventory_stocktakes BEGIN SELECT RAISE(ABORT,'Stocktake immutable'); END;
CREATE TRIGGER IF NOT EXISTS stocktake_no_delete BEFORE DELETE ON inventory_stocktakes BEGIN SELECT RAISE(ABORT,'Stocktake immutable'); END;
CREATE TRIGGER IF NOT EXISTS stocktake_line_no_update BEFORE UPDATE ON inventory_stocktake_lines BEGIN SELECT RAISE(ABORT,'Stocktake line immutable'); END;
CREATE TRIGGER IF NOT EXISTS stocktake_line_no_delete BEFORE DELETE ON inventory_stocktake_lines BEGIN SELECT RAISE(ABORT,'Stocktake line immutable'); END;
CREATE TRIGGER IF NOT EXISTS stocktake_proof_no_update BEFORE UPDATE ON stocktake_proofs BEGIN SELECT RAISE(ABORT,'Stocktake proof immutable'); END;
CREATE TRIGGER IF NOT EXISTS stocktake_proof_no_delete BEFORE DELETE ON stocktake_proofs BEGIN SELECT RAISE(ABORT,'Stocktake proof immutable'); END;
CREATE TRIGGER IF NOT EXISTS stocktake_proof_single_target BEFORE INSERT ON stocktake_proofs WHEN EXISTS(SELECT 1 FROM adjustment_batch_proofs WHERE upload_id=NEW.upload_id) BEGIN SELECT RAISE(ABORT,'Proof already targets batch'); END;
CREATE TRIGGER IF NOT EXISTS adjustment_proof_single_target BEFORE INSERT ON adjustment_batch_proofs WHEN EXISTS(SELECT 1 FROM stocktake_proofs WHERE upload_id=NEW.upload_id) BEGIN SELECT RAISE(ABORT,'Proof already targets stocktake'); END;

CREATE TRIGGER IF NOT EXISTS stocktake_blocks_batch_correction BEFORE INSERT ON inventory_adjustment_batch_corrections WHEN EXISTS(SELECT 1 FROM inventory_stocktakes WHERE batch_id=NEW.batch_id) BEGIN SELECT RAISE(ABORT,'Stocktake requires a new physical count'); END;
