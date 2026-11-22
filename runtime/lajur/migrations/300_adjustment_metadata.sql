CREATE TABLE IF NOT EXISTS inventory_adjustment_metadata(
 operation_id TEXT PRIMARY KEY REFERENCES inventory_operations(id),reference TEXT NOT NULL,
 responsible_user_id TEXT REFERENCES users(id),responsible_name TEXT NOT NULL,
 performed_by_user_id TEXT REFERENCES users(id),performed_by_name TEXT NOT NULL,
 policy_revision INTEGER NOT NULL CHECK(policy_revision>=0),product_snapshot_json TEXT NOT NULL,warehouse_name TEXT NOT NULL,created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inventory_adjustment_tags(
 operation_id TEXT NOT NULL REFERENCES inventory_adjustment_metadata(operation_id),
 tag_id TEXT NOT NULL REFERENCES configuration_records(id),name_snapshot TEXT NOT NULL,
 PRIMARY KEY(operation_id,tag_id)
);
CREATE TRIGGER IF NOT EXISTS inventory_adjustment_metadata_kind BEFORE INSERT ON inventory_adjustment_metadata WHEN (SELECT kind FROM inventory_operations WHERE id=NEW.operation_id)<>'adjustment' BEGIN SELECT RAISE(ABORT,'Adjustment metadata requires adjustment operation'); END;
CREATE TRIGGER IF NOT EXISTS inventory_adjustment_metadata_no_update BEFORE UPDATE ON inventory_adjustment_metadata BEGIN SELECT RAISE(ABORT,'Adjustment metadata immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_adjustment_metadata_no_delete BEFORE DELETE ON inventory_adjustment_metadata BEGIN SELECT RAISE(ABORT,'Adjustment metadata immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_adjustment_tags_no_update BEFORE UPDATE ON inventory_adjustment_tags BEGIN SELECT RAISE(ABORT,'Adjustment tags immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_adjustment_tags_no_delete BEFORE DELETE ON inventory_adjustment_tags BEGIN SELECT RAISE(ABORT,'Adjustment tags immutable'); END;
