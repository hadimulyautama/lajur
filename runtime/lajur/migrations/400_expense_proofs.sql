CREATE TABLE IF NOT EXISTS expense_proofs(
 upload_id TEXT PRIMARY KEY REFERENCES adjustment_uploads(id),
 document_id TEXT NOT NULL REFERENCES expense_profiles(document_id),created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS expense_proof_document ON expense_proofs(document_id);
CREATE TRIGGER IF NOT EXISTS expense_proof_no_update BEFORE UPDATE ON expense_proofs BEGIN SELECT RAISE(ABORT,'Expense proof immutable'); END;
CREATE TRIGGER IF NOT EXISTS expense_proof_no_delete BEFORE DELETE ON expense_proofs BEGIN SELECT RAISE(ABORT,'Expense proof immutable'); END;
CREATE TRIGGER IF NOT EXISTS expense_proof_after_post BEFORE INSERT ON expense_proofs
WHEN EXISTS(SELECT 1 FROM journal_entries WHERE document_id=NEW.document_id AND state='posted')
BEGIN SELECT RAISE(ABORT,'Initial expense proof must be linked before posting'); END;
