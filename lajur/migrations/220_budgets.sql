CREATE TABLE IF NOT EXISTS budget_versions(
 id TEXT PRIMARY KEY, period TEXT NOT NULL, revision INTEGER NOT NULL CHECK(revision>0),
 mode TEXT NOT NULL CHECK(mode IN ('warning','block')), reason TEXT NOT NULL,
 line_count INTEGER NOT NULL CHECK(line_count BETWEEN 1 AND 1000),
 created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL,
 UNIQUE(period,revision)
);
CREATE TABLE IF NOT EXISTS budget_lines(
 version_id TEXT NOT NULL REFERENCES budget_versions(id), account_id TEXT NOT NULL REFERENCES accounts(id),
 amount_minor INTEGER NOT NULL CHECK(amount_minor>=0 AND amount_minor<=100000000000000),
 PRIMARY KEY(version_id,account_id)
);
CREATE TRIGGER IF NOT EXISTS budget_version_no_update BEFORE UPDATE ON budget_versions BEGIN SELECT RAISE(ABORT,'Revisi anggaran immutable'); END;
CREATE TRIGGER IF NOT EXISTS budget_version_no_delete BEFORE DELETE ON budget_versions BEGIN SELECT RAISE(ABORT,'Revisi anggaran tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS budget_line_no_update BEFORE UPDATE ON budget_lines BEGIN SELECT RAISE(ABORT,'Baris anggaran immutable'); END;
CREATE TRIGGER IF NOT EXISTS budget_line_no_delete BEFORE DELETE ON budget_lines BEGIN SELECT RAISE(ABORT,'Baris anggaran tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS budget_line_sealed BEFORE INSERT ON budget_lines
WHEN (SELECT COUNT(*) FROM budget_lines WHERE version_id=NEW.version_id)>=(SELECT line_count FROM budget_versions WHERE id=NEW.version_id)
BEGIN SELECT RAISE(ABORT,'Revisi anggaran telah lengkap/sealed'); END;
