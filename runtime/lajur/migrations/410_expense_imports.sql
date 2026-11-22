CREATE TABLE IF NOT EXISTS expense_import_batches(
 id TEXT PRIMARY KEY,source_namespace TEXT NOT NULL,format TEXT NOT NULL CHECK(format='lajur-synthetic-expenses-v1'),
 content_sha256 TEXT NOT NULL,raw_csv TEXT NOT NULL,documents_json TEXT NOT NULL,
 document_count INTEGER NOT NULL CHECK(document_count BETWEEN 1 AND 100),line_count INTEGER NOT NULL CHECK(line_count BETWEEN 1 AND 500),
 created_by TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL,
 UNIQUE(created_by,source_namespace,content_sha256)
);
CREATE TABLE IF NOT EXISTS expense_import_sources(
 source_namespace TEXT NOT NULL,source_id TEXT NOT NULL,source_sha256 TEXT NOT NULL,
 document_id TEXT NOT NULL UNIQUE REFERENCES expense_profiles(document_id),
 batch_id TEXT NOT NULL REFERENCES expense_import_batches(id),PRIMARY KEY(source_namespace,source_id),
 UNIQUE(source_namespace,source_id,document_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS expense_profile_doc_line ON expense_profile_lines(document_id,id);
CREATE TABLE IF NOT EXISTS expense_import_line_sources(
 source_namespace TEXT NOT NULL,source_id TEXT NOT NULL,line_source_id TEXT NOT NULL,
 document_id TEXT NOT NULL REFERENCES expense_profiles(document_id),expense_line_id TEXT NOT NULL UNIQUE,
 PRIMARY KEY(source_namespace,source_id,line_source_id),
 FOREIGN KEY(source_namespace,source_id,document_id) REFERENCES expense_import_sources(source_namespace,source_id,document_id),
 FOREIGN KEY(document_id,expense_line_id) REFERENCES expense_profile_lines(document_id,id)
);
CREATE TABLE IF NOT EXISTS expense_import_commits(
 batch_id TEXT PRIMARY KEY REFERENCES expense_import_batches(id),expected_state_hash TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS expense_import_batch_no_update BEFORE UPDATE ON expense_import_batches BEGIN SELECT RAISE(ABORT,'Expense import batch immutable'); END;
CREATE TRIGGER IF NOT EXISTS expense_import_batch_no_delete BEFORE DELETE ON expense_import_batches BEGIN SELECT RAISE(ABORT,'Expense import batch immutable'); END;
CREATE TRIGGER IF NOT EXISTS expense_import_source_no_update BEFORE UPDATE ON expense_import_sources BEGIN SELECT RAISE(ABORT,'Expense import source immutable'); END;
CREATE TRIGGER IF NOT EXISTS expense_import_source_no_delete BEFORE DELETE ON expense_import_sources BEGIN SELECT RAISE(ABORT,'Expense import source immutable'); END;
CREATE TRIGGER IF NOT EXISTS expense_import_line_no_update BEFORE UPDATE ON expense_import_line_sources BEGIN SELECT RAISE(ABORT,'Expense import line source immutable'); END;
CREATE TRIGGER IF NOT EXISTS expense_import_line_no_delete BEFORE DELETE ON expense_import_line_sources BEGIN SELECT RAISE(ABORT,'Expense import line source immutable'); END;
CREATE TRIGGER IF NOT EXISTS expense_import_commit_no_update BEFORE UPDATE ON expense_import_commits BEGIN SELECT RAISE(ABORT,'Expense import commit immutable'); END;
CREATE TRIGGER IF NOT EXISTS expense_import_commit_no_delete BEFORE DELETE ON expense_import_commits BEGIN SELECT RAISE(ABORT,'Expense import commit immutable'); END;
