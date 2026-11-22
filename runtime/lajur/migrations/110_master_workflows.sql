CREATE TABLE IF NOT EXISTS contact_groups(
 id TEXT PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
 active INTEGER NOT NULL CHECK(active IN (0,1)), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS master_workflow_profiles(
 entity_kind TEXT NOT NULL CHECK(entity_kind IN ('account','contact','rack','group')),
 entity_id TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision>=0),
 payload_json TEXT NOT NULL, updated_by TEXT NOT NULL REFERENCES users(id), updated_at TEXT NOT NULL,
 PRIMARY KEY(entity_kind,entity_id)
);
CREATE TABLE IF NOT EXISTS master_workflow_versions(
 id TEXT PRIMARY KEY, entity_kind TEXT NOT NULL CHECK(entity_kind IN ('account','contact','rack','group')),
 entity_id TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision>=0),
 snapshot_json TEXT NOT NULL, actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL,
 UNIQUE(entity_kind,entity_id,revision)
);
CREATE TRIGGER IF NOT EXISTS master_workflow_version_no_update BEFORE UPDATE ON master_workflow_versions
BEGIN SELECT RAISE(ABORT,'Histori master lanjutan immutable'); END;
CREATE TRIGGER IF NOT EXISTS master_workflow_version_no_delete BEFORE DELETE ON master_workflow_versions
BEGIN SELECT RAISE(ABORT,'Histori master lanjutan immutable'); END;
CREATE TRIGGER IF NOT EXISTS account_hierarchy_insert BEFORE INSERT ON accounts
WHEN NEW.parent_id IS NOT NULL AND (NEW.parent_id=NEW.id OR NOT EXISTS(
 SELECT 1 FROM accounts p WHERE p.id=NEW.parent_id AND p.kind=NEW.kind))
BEGIN SELECT RAISE(ABORT,'Induk akun wajib berbeda dan dalam kategori yang sama'); END;
CREATE TRIGGER IF NOT EXISTS account_hierarchy_update BEFORE UPDATE OF parent_id,kind ON accounts
WHEN (NEW.parent_id IS NOT NULL AND (NEW.parent_id=NEW.id OR NOT EXISTS(
 SELECT 1 FROM accounts p WHERE p.id=NEW.parent_id AND p.kind=NEW.kind)))
 OR EXISTS(SELECT 1 FROM accounts c WHERE c.parent_id=NEW.id AND c.kind<>NEW.kind)
 OR (NEW.parent_id IS NOT NULL AND EXISTS(
 WITH RECURSIVE ancestors(id,parent_id) AS (
 SELECT id,parent_id FROM accounts WHERE id=NEW.parent_id
 UNION SELECT p.id,p.parent_id FROM accounts p JOIN ancestors a ON p.id=a.parent_id
 ) SELECT 1 FROM ancestors WHERE id=NEW.id))
BEGIN SELECT RAISE(ABORT,'Hierarki akun tidak boleh siklus atau lintas kategori'); END;
