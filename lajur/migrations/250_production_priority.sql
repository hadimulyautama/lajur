CREATE TABLE IF NOT EXISTS production_priority_versions (
 id TEXT PRIMARY KEY, revision INTEGER NOT NULL UNIQUE CHECK(revision>0),
 mode TEXT NOT NULL CHECK(mode IN ('oldest_created','manual')),
 reason TEXT NOT NULL, actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS production_priority_items (
 version_id TEXT NOT NULL REFERENCES production_priority_versions(id),
 plan_id TEXT NOT NULL REFERENCES inventory_production_plans(id),
 position INTEGER NOT NULL CHECK(position>0),
 PRIMARY KEY(version_id,plan_id), UNIQUE(version_id,position)
);
CREATE TRIGGER IF NOT EXISTS production_priority_versions_no_update BEFORE UPDATE ON production_priority_versions BEGIN SELECT RAISE(ABORT,'immutable production priority version'); END;
CREATE TRIGGER IF NOT EXISTS production_priority_versions_no_delete BEFORE DELETE ON production_priority_versions BEGIN SELECT RAISE(ABORT,'immutable production priority version'); END;
CREATE TRIGGER IF NOT EXISTS production_priority_items_no_update BEFORE UPDATE ON production_priority_items BEGIN SELECT RAISE(ABORT,'immutable production priority order'); END;
CREATE TRIGGER IF NOT EXISTS production_priority_items_no_delete BEFORE DELETE ON production_priority_items BEGIN SELECT RAISE(ABORT,'immutable production priority order'); END;
