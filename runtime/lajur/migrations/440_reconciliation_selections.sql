CREATE TABLE IF NOT EXISTS bank_selection_drafts(
 id TEXT PRIMARY KEY,account_id TEXT NOT NULL REFERENCES accounts(id),
 user_id TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS bank_selection_versions(
 id TEXT PRIMARY KEY,draft_id TEXT NOT NULL REFERENCES bank_selection_drafts(id),
 revision INTEGER NOT NULL CHECK(revision>0),state TEXT NOT NULL CHECK(state IN ('open','cancelled','finalized')),
 action TEXT NOT NULL CHECK(action IN ('created','selection','removed','cleared','settings','cancelled','finalized')),
 date_tolerance_days INTEGER NOT NULL CHECK(date_tolerance_days>=0 AND date_tolerance_days<=31),
 match_id TEXT UNIQUE REFERENCES bank_reconciliation_groups(id),reason TEXT NOT NULL,
 actor_id TEXT NOT NULL REFERENCES users(id),actor_name TEXT NOT NULL,created_at TEXT NOT NULL,
 UNIQUE(draft_id,revision),CHECK((state='finalized' AND match_id IS NOT NULL) OR (state<>'finalized' AND match_id IS NULL))
);
CREATE TABLE IF NOT EXISTS bank_selection_statements(
 version_id TEXT NOT NULL REFERENCES bank_selection_versions(id),
 statement_line_id TEXT NOT NULL REFERENCES bank_statement_lines(id),
 PRIMARY KEY(version_id,statement_line_id)
);
CREATE TABLE IF NOT EXISTS bank_selection_journals(
 version_id TEXT NOT NULL REFERENCES bank_selection_versions(id),
 journal_line_id TEXT NOT NULL REFERENCES journal_lines(id),
 PRIMARY KEY(version_id,journal_line_id)
);
CREATE TABLE IF NOT EXISTS bank_selection_seals(
 version_id TEXT PRIMARY KEY REFERENCES bank_selection_versions(id)
);
CREATE INDEX IF NOT EXISTS bank_selection_owner_account ON bank_selection_drafts(user_id,account_id,created_at,id);
CREATE TRIGGER IF NOT EXISTS bank_selection_draft_no_update BEFORE UPDATE ON bank_selection_drafts BEGIN SELECT RAISE(ABORT,'Draft rekonsiliasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_draft_no_delete BEFORE DELETE ON bank_selection_drafts BEGIN SELECT RAISE(ABORT,'Draft rekonsiliasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_version_no_update BEFORE UPDATE ON bank_selection_versions BEGIN SELECT RAISE(ABORT,'Versi pilihan immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_version_no_delete BEFORE DELETE ON bank_selection_versions BEGIN SELECT RAISE(ABORT,'Versi pilihan immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_version_order BEFORE INSERT ON bank_selection_versions WHEN NEW.revision<>COALESCE((SELECT MAX(revision) FROM bank_selection_versions WHERE draft_id=NEW.draft_id),0)+1 BEGIN SELECT RAISE(ABORT,'Revisi pilihan tidak berurutan'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_version_terminal BEFORE INSERT ON bank_selection_versions WHEN EXISTS(SELECT 1 FROM bank_selection_versions WHERE draft_id=NEW.draft_id AND state<>'open') BEGIN SELECT RAISE(ABORT,'Draft pilihan sudah ditutup'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_version_actor BEFORE INSERT ON bank_selection_versions WHEN NEW.actor_id<>(SELECT user_id FROM bank_selection_drafts WHERE id=NEW.draft_id) BEGIN SELECT RAISE(ABORT,'Draft hanya milik pembuat'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_version_bank BEFORE INSERT ON bank_selection_versions WHEN NEW.match_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM bank_reconciliation_groups g JOIN bank_selection_drafts d ON d.account_id=g.account_id WHERE d.id=NEW.draft_id AND g.id=NEW.match_id) BEGIN SELECT RAISE(ABORT,'Grup bukan dari rekening draft'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_statement_frozen BEFORE INSERT ON bank_selection_statements WHEN EXISTS(SELECT 1 FROM bank_selection_seals WHERE version_id=NEW.version_id) BEGIN SELECT RAISE(ABORT,'Pilihan telah disegel'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_journal_frozen BEFORE INSERT ON bank_selection_journals WHEN EXISTS(SELECT 1 FROM bank_selection_seals WHERE version_id=NEW.version_id) BEGIN SELECT RAISE(ABORT,'Pilihan telah disegel'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_statement_bank BEFORE INSERT ON bank_selection_statements WHEN NOT EXISTS(SELECT 1 FROM bank_selection_versions v JOIN bank_selection_drafts d ON d.id=v.draft_id JOIN bank_statement_lines s ON s.account_id=d.account_id WHERE v.id=NEW.version_id AND s.id=NEW.statement_line_id) BEGIN SELECT RAISE(ABORT,'Statement bukan dari rekening draft'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_journal_bank BEFORE INSERT ON bank_selection_journals WHEN NOT EXISTS(SELECT 1 FROM bank_selection_versions v JOIN bank_selection_drafts d ON d.id=v.draft_id JOIN journal_lines l ON l.account_id=d.account_id WHERE v.id=NEW.version_id AND l.id=NEW.journal_line_id) BEGIN SELECT RAISE(ABORT,'Jurnal bukan dari rekening draft'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_statement_limit BEFORE INSERT ON bank_selection_statements WHEN (SELECT COUNT(*) FROM bank_selection_statements WHERE version_id=NEW.version_id)>=200 BEGIN SELECT RAISE(ABORT,'Maksimum200 statement'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_journal_limit BEFORE INSERT ON bank_selection_journals WHEN (SELECT COUNT(*) FROM bank_selection_journals WHERE version_id=NEW.version_id)>=200 BEGIN SELECT RAISE(ABORT,'Maksimum200 jurnal'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_statement_no_update BEFORE UPDATE ON bank_selection_statements BEGIN SELECT RAISE(ABORT,'Pilihan immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_statement_no_delete BEFORE DELETE ON bank_selection_statements BEGIN SELECT RAISE(ABORT,'Pilihan immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_journal_no_update BEFORE UPDATE ON bank_selection_journals BEGIN SELECT RAISE(ABORT,'Pilihan immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_journal_no_delete BEFORE DELETE ON bank_selection_journals BEGIN SELECT RAISE(ABORT,'Pilihan immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_seal_no_update BEFORE UPDATE ON bank_selection_seals BEGIN SELECT RAISE(ABORT,'Segel pilihan immutable'); END;
CREATE TRIGGER IF NOT EXISTS bank_selection_seal_no_delete BEFORE DELETE ON bank_selection_seals BEGIN SELECT RAISE(ABORT,'Segel pilihan immutable'); END;
