CREATE TABLE IF NOT EXISTS progress_contract_lines(
 id TEXT PRIMARY KEY,contract_id TEXT NOT NULL REFERENCES progress_contracts(id),
 sequence INTEGER NOT NULL CHECK(sequence>0),product_id TEXT NOT NULL REFERENCES products(id),
 net_minor INTEGER NOT NULL CHECK(net_minor>0),tax_basis_points INTEGER NOT NULL CHECK(tax_basis_points>=0 AND tax_basis_points<=10000),
 revenue_account_id TEXT NOT NULL REFERENCES accounts(id),tax_account_id TEXT NOT NULL REFERENCES accounts(id),snapshot_json TEXT NOT NULL,
 UNIQUE(contract_id,sequence),UNIQUE(contract_id,product_id)
);
CREATE TABLE IF NOT EXISTS progress_stage_lines(
 stage_id TEXT NOT NULL REFERENCES progress_stages(id),line_id TEXT NOT NULL REFERENCES progress_contract_lines(id),
 amount_minor INTEGER NOT NULL CHECK(amount_minor>0),PRIMARY KEY(stage_id,line_id)
);
CREATE TABLE IF NOT EXISTS progress_issue_lines(
 stage_id TEXT NOT NULL,line_id TEXT NOT NULL,invoice_line_id TEXT NOT NULL UNIQUE REFERENCES trade_lines(id),
 PRIMARY KEY(stage_id,line_id),FOREIGN KEY(stage_id,line_id) REFERENCES progress_stage_lines(stage_id,line_id)
);
CREATE TRIGGER IF NOT EXISTS progress_contract_lines_no_update BEFORE UPDATE ON progress_contract_lines BEGIN SELECT RAISE(ABORT,'Contract lines immutable'); END;
CREATE TRIGGER IF NOT EXISTS progress_contract_lines_no_delete BEFORE DELETE ON progress_contract_lines BEGIN SELECT RAISE(ABORT,'Contract lines immutable'); END;
CREATE TRIGGER IF NOT EXISTS progress_stage_lines_no_update BEFORE UPDATE ON progress_stage_lines BEGIN SELECT RAISE(ABORT,'Stage allocation immutable'); END;
CREATE TRIGGER IF NOT EXISTS progress_stage_lines_no_delete BEFORE DELETE ON progress_stage_lines BEGIN SELECT RAISE(ABORT,'Stage allocation immutable'); END;
CREATE TRIGGER IF NOT EXISTS progress_issue_lines_no_update BEFORE UPDATE ON progress_issue_lines BEGIN SELECT RAISE(ABORT,'Stage invoice link immutable'); END;
CREATE TRIGGER IF NOT EXISTS progress_issue_lines_no_delete BEFORE DELETE ON progress_issue_lines BEGIN SELECT RAISE(ABORT,'Stage invoice link immutable'); END;
