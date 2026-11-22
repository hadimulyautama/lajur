CREATE TABLE IF NOT EXISTS company_policy_settings(
 section TEXT PRIMARY KEY, revision INTEGER NOT NULL CHECK(revision>0), values_json TEXT NOT NULL,
 updated_by TEXT NOT NULL REFERENCES users(id), updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS company_policy_versions(
 id TEXT PRIMARY KEY, section TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision>0),
 snapshot_json TEXT NOT NULL, actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL,
 UNIQUE(section,revision)
);
CREATE TRIGGER IF NOT EXISTS company_policy_version_no_update BEFORE UPDATE ON company_policy_versions
BEGIN SELECT RAISE(ABORT,'Versi kebijakan immutable'); END;
CREATE TRIGGER IF NOT EXISTS company_policy_version_no_delete BEFORE DELETE ON company_policy_versions
BEGIN SELECT RAISE(ABORT,'Versi kebijakan immutable'); END;
