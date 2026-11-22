CREATE TABLE IF NOT EXISTS bank_accounts(
 account_id TEXT PRIMARY KEY REFERENCES accounts(id), bank_name TEXT NOT NULL DEFAULT '',
 created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS bank_operations(
 id TEXT PRIMARY KEY, document_id TEXT NOT NULL UNIQUE REFERENCES documents(id),
 direction TEXT NOT NULL CHECK(direction IN ('receive','spend','transfer')),
 account_id TEXT NOT NULL REFERENCES accounts(id), counter_account_id TEXT NOT NULL REFERENCES accounts(id),
 amount_minor INTEGER NOT NULL CHECK(amount_minor>0), created_at TEXT NOT NULL,
 CHECK(account_id<>counter_account_id)
);
CREATE TABLE IF NOT EXISTS bank_statement_sources(
 statement_line_id TEXT PRIMARY KEY REFERENCES bank_statement_lines(id),
 account_id TEXT NOT NULL REFERENCES accounts(id), source_id TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL,
 UNIQUE(account_id,source_id)
);
CREATE TABLE IF NOT EXISTS bank_reconciliation_groups(
 id TEXT PRIMARY KEY, account_id TEXT NOT NULL REFERENCES accounts(id), amount_minor INTEGER NOT NULL CHECK(amount_minor<>0),
 actor_id TEXT NOT NULL REFERENCES users(id), date_tolerance_days INTEGER NOT NULL,
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS bank_reconciliation_statements(
 match_id TEXT NOT NULL REFERENCES bank_reconciliation_groups(id),
 statement_line_id TEXT NOT NULL REFERENCES bank_statement_lines(id),
 PRIMARY KEY(match_id,statement_line_id)
);
CREATE TABLE IF NOT EXISTS bank_reconciliation_journals(
 match_id TEXT NOT NULL REFERENCES bank_reconciliation_groups(id),
 journal_line_id TEXT NOT NULL REFERENCES journal_lines(id),
 PRIMARY KEY(match_id,journal_line_id)
);
CREATE TABLE IF NOT EXISTS bank_reconciliation_claims(
 target_kind TEXT NOT NULL CHECK(target_kind IN ('statement','journal')), target_id TEXT NOT NULL,
 match_id TEXT NOT NULL REFERENCES bank_reconciliation_groups(id), PRIMARY KEY(target_kind,target_id)
);
CREATE TABLE IF NOT EXISTS bank_reconciliation_reversals(
 match_id TEXT PRIMARY KEY REFERENCES bank_reconciliation_groups(id), actor_id TEXT NOT NULL REFERENCES users(id),
 reason TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS bank_statement_immutable_update BEFORE UPDATE ON bank_statement_lines BEGIN SELECT RAISE(ABORT,'Statement immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_statement_immutable_delete BEFORE DELETE ON bank_statement_lines BEGIN SELECT RAISE(ABORT,'Statement immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_match_immutable_update BEFORE UPDATE ON bank_reconciliation_groups BEGIN SELECT RAISE(ABORT,'Histori rekonsiliasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_match_immutable_delete BEFORE DELETE ON bank_reconciliation_groups BEGIN SELECT RAISE(ABORT,'Histori rekonsiliasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_match_stmt_immutable_update BEFORE UPDATE ON bank_reconciliation_statements BEGIN SELECT RAISE(ABORT,'Histori rekonsiliasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_match_stmt_immutable_delete BEFORE DELETE ON bank_reconciliation_statements BEGIN SELECT RAISE(ABORT,'Histori rekonsiliasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_match_jrn_immutable_update BEFORE UPDATE ON bank_reconciliation_journals BEGIN SELECT RAISE(ABORT,'Histori rekonsiliasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_match_jrn_immutable_delete BEFORE DELETE ON bank_reconciliation_journals BEGIN SELECT RAISE(ABORT,'Histori rekonsiliasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_unmatch_immutable_update BEFORE UPDATE ON bank_reconciliation_reversals BEGIN SELECT RAISE(ABORT,'Histori rekonsiliasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_unmatch_immutable_delete BEFORE DELETE ON bank_reconciliation_reversals BEGIN SELECT RAISE(ABORT,'Histori rekonsiliasi immutable'); END;
CREATE TABLE IF NOT EXISTS attachment_info(
 attachment_id TEXT PRIMARY KEY REFERENCES attachments(id), content_type TEXT NOT NULL,
 actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS attachment_trade_targets(
 attachment_id TEXT PRIMARY KEY REFERENCES attachments(id),
 trade_document_id TEXT NOT NULL REFERENCES trade_documents(id)
);
CREATE INDEX IF NOT EXISTS attachment_trade_target ON attachment_trade_targets(trade_document_id);
CREATE TRIGGER IF NOT EXISTS attachment_trade_immutable_update BEFORE UPDATE ON attachment_trade_targets BEGIN SELECT RAISE(ABORT,'Relasi lampiran immutable'); END;
CREATE TRIGGER IF NOT EXISTS attachment_trade_immutable_delete BEFORE DELETE ON attachment_trade_targets BEGIN SELECT RAISE(ABORT,'Relasi lampiran immutable'); END;
CREATE INDEX IF NOT EXISTS attachment_document_hash ON attachments(document_id,filename,content_sha256);
CREATE TRIGGER IF NOT EXISTS attachment_immutable_update BEFORE UPDATE ON attachments BEGIN SELECT RAISE(ABORT,'Arsip lampiran immutable'); END;
CREATE TRIGGER IF NOT EXISTS attachment_immutable_delete BEFORE DELETE ON attachments BEGIN SELECT RAISE(ABORT,'Arsip lampiran immutable'); END;
CREATE TABLE IF NOT EXISTS synthetic_stage_batches(
 batch_id TEXT PRIMARY KEY REFERENCES import_batches(id), content_sha256 TEXT NOT NULL, format TEXT NOT NULL,
 errors_json TEXT NOT NULL DEFAULT '[]', imported_at TEXT,
 UNIQUE(content_sha256)
);
CREATE TABLE IF NOT EXISTS synthetic_stage_records(
 batch_id TEXT NOT NULL REFERENCES import_batches(id), source_record_id TEXT NOT NULL REFERENCES source_records(id),
 PRIMARY KEY(batch_id,source_record_id)
);
CREATE TABLE IF NOT EXISTS archived_source_documents(
 id TEXT PRIMARY KEY, source_record_id TEXT NOT NULL UNIQUE REFERENCES source_records(id),
 payload_json TEXT NOT NULL, created_at TEXT NOT NULL
);
