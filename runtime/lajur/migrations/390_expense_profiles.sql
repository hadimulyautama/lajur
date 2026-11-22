CREATE TABLE IF NOT EXISTS expense_profiles(
 document_id TEXT PRIMARY KEY REFERENCES documents(id),
 claim_id TEXT UNIQUE REFERENCES expense_claims(id),
 mode TEXT NOT NULL CHECK(mode IN ('direct','deferred')),
 bank_account_id TEXT REFERENCES accounts(id),
 net_minor INTEGER NOT NULL CHECK(net_minor>0),
 tax_minor INTEGER NOT NULL CHECK(tax_minor>=0),
 withholding_minor INTEGER NOT NULL CHECK(withholding_minor>=0),
 payable_minor INTEGER NOT NULL CHECK(payable_minor>0 AND payable_minor=net_minor+tax_minor-withholding_minor),
 snapshot_json TEXT NOT NULL,
 CHECK((mode='direct' AND bank_account_id IS NOT NULL AND claim_id IS NULL) OR
       (mode='deferred' AND bank_account_id IS NULL AND claim_id IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS expense_profile_lines(
 id TEXT PRIMARY KEY,document_id TEXT NOT NULL REFERENCES expense_profiles(document_id),
 sequence INTEGER NOT NULL CHECK(sequence>=0),expense_account_id TEXT NOT NULL REFERENCES accounts(id),
 description TEXT NOT NULL,net_minor INTEGER NOT NULL CHECK(net_minor>0),
 tax_minor INTEGER NOT NULL CHECK(tax_minor>=0),tax_account_id TEXT REFERENCES accounts(id),
 snapshot_json TEXT NOT NULL,UNIQUE(document_id,sequence),
 CHECK(tax_minor=0 OR tax_account_id IS NOT NULL)
);
CREATE TRIGGER IF NOT EXISTS expense_profile_no_update BEFORE UPDATE ON expense_profiles BEGIN SELECT RAISE(ABORT,'Expense profile immutable'); END;
CREATE TRIGGER IF NOT EXISTS expense_profile_no_delete BEFORE DELETE ON expense_profiles BEGIN SELECT RAISE(ABORT,'Expense profile immutable'); END;
CREATE TRIGGER IF NOT EXISTS expense_profile_line_no_update BEFORE UPDATE ON expense_profile_lines BEGIN SELECT RAISE(ABORT,'Expense line immutable'); END;
CREATE TRIGGER IF NOT EXISTS expense_profile_line_no_delete BEFORE DELETE ON expense_profile_lines BEGIN SELECT RAISE(ABORT,'Expense line immutable'); END;
CREATE TRIGGER IF NOT EXISTS expense_profile_line_after_post BEFORE INSERT ON expense_profile_lines
WHEN EXISTS(SELECT 1 FROM journal_entries WHERE document_id=NEW.document_id AND state='posted')
BEGIN SELECT RAISE(ABORT,'Posted expense lines immutable'); END;
