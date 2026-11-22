CREATE TABLE IF NOT EXISTS production_material_snapshots(
 plan_id TEXT PRIMARY KEY REFERENCES inventory_production_plans(id),
 operation_id TEXT NOT NULL UNIQUE REFERENCES inventory_operations(id),
 snapshot_json TEXT NOT NULL,
 created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS production_material_snapshot_no_update BEFORE UPDATE ON production_material_snapshots
BEGIN SELECT RAISE(ABORT,'Kecukupan material saat realisasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS production_material_snapshot_no_delete BEFORE DELETE ON production_material_snapshots
BEGIN SELECT RAISE(ABORT,'Snapshot realisasi tidak dapat dihapus'); END;
