CREATE TABLE IF NOT EXISTS asset_corrections(
 id TEXT PRIMARY KEY,
 asset_id TEXT NOT NULL REFERENCES assets(id),
 kind TEXT NOT NULL CHECK(kind IN ('restore_disposal','cost_correction')),
 effective_date TEXT NOT NULL,
 original_event_id TEXT REFERENCES asset_events(id),
 document_id TEXT UNIQUE REFERENCES documents(id),
 amount_minor INTEGER NOT NULL,
 reason TEXT NOT NULL,
 before_json TEXT NOT NULL,
 after_json TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id),
 created_at TEXT NOT NULL,
 CHECK((kind='restore_disposal' AND original_event_id IS NOT NULL) OR kind='cost_correction')
);
CREATE UNIQUE INDEX IF NOT EXISTS asset_restore_once ON asset_corrections(original_event_id) WHERE kind='restore_disposal';
CREATE INDEX IF NOT EXISTS asset_correction_history ON asset_corrections(asset_id,effective_date);
CREATE TRIGGER IF NOT EXISTS immutable_asset_correction_update BEFORE UPDATE ON asset_corrections
BEGIN SELECT RAISE(ABORT,'Koreksi aset immutable'); END;
CREATE TRIGGER IF NOT EXISTS immutable_asset_correction_delete BEFORE DELETE ON asset_corrections
BEGIN SELECT RAISE(ABORT,'Koreksi aset tidak dapat dihapus'); END;
