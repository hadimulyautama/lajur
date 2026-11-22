CREATE TABLE IF NOT EXISTS asset_scheduler_versions(
 id TEXT PRIMARY KEY,
 revision INTEGER NOT NULL UNIQUE CHECK(revision>0),
 enabled INTEGER NOT NULL CHECK(enabled IN (0,1)),
 timezone TEXT NOT NULL,
 first_month TEXT NOT NULL,
 actor_id TEXT NOT NULL REFERENCES users(id),
 membership_id TEXT NOT NULL,
 authority_hash TEXT NOT NULL,
 reason TEXT NOT NULL,
 created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS immutable_asset_scheduler_update BEFORE UPDATE ON asset_scheduler_versions
BEGIN SELECT RAISE(ABORT,'Konfigurasi penyusutan harus memakai revisi baru'); END;
CREATE TRIGGER IF NOT EXISTS immutable_asset_scheduler_delete BEFORE DELETE ON asset_scheduler_versions
BEGIN SELECT RAISE(ABORT,'Histori konfigurasi penyusutan tidak dapat dihapus'); END;
CREATE TABLE IF NOT EXISTS asset_scheduler_revocations(
 version_id TEXT PRIMARY KEY REFERENCES asset_scheduler_versions(id),
 reason TEXT NOT NULL,
 created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS immutable_asset_scheduler_revocation_update BEFORE UPDATE ON asset_scheduler_revocations
BEGIN SELECT RAISE(ABORT,'Pencabutan otoritas otomatisasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS immutable_asset_scheduler_revocation_delete BEFORE DELETE ON asset_scheduler_revocations
BEGIN SELECT RAISE(ABORT,'Pencabutan otoritas otomatisasi tidak dapat dihapus'); END;
