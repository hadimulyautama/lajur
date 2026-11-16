CREATE TABLE IF NOT EXISTS contract_amendments(
 id TEXT PRIMARY KEY,contract_id TEXT NOT NULL REFERENCES progress_contracts(id),
 revision INTEGER NOT NULL CHECK(revision>0),effective_date TEXT NOT NULL,reason TEXT NOT NULL,
 old_net_minor INTEGER NOT NULL CHECK(old_net_minor>0),new_net_minor INTEGER NOT NULL CHECK(new_net_minor>0),
 old_gross_minor INTEGER NOT NULL CHECK(old_gross_minor>0),new_gross_minor INTEGER NOT NULL CHECK(new_gross_minor>0),
 actor_id TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL,UNIQUE(contract_id,revision)
);
CREATE TABLE IF NOT EXISTS contract_amendment_lines(
 amendment_id TEXT NOT NULL REFERENCES contract_amendments(id),line_id TEXT NOT NULL REFERENCES progress_contract_lines(id),
 old_net_minor INTEGER NOT NULL CHECK(old_net_minor>=0),new_net_minor INTEGER NOT NULL CHECK(new_net_minor>=0),
 added INTEGER NOT NULL CHECK(added IN(0,1)),PRIMARY KEY(amendment_id,line_id)
);
CREATE TABLE IF NOT EXISTS stage_contract_revisions(
 stage_id TEXT PRIMARY KEY REFERENCES progress_stages(id),amendment_id TEXT REFERENCES contract_amendments(id)
);
CREATE TRIGGER IF NOT EXISTS contract_amendments_no_update BEFORE UPDATE ON contract_amendments BEGIN SELECT RAISE(ABORT,'Contract amendment immutable'); END;
CREATE TRIGGER IF NOT EXISTS contract_amendments_no_delete BEFORE DELETE ON contract_amendments BEGIN SELECT RAISE(ABORT,'Contract amendment immutable'); END;
CREATE TRIGGER IF NOT EXISTS contract_amendment_lines_no_update BEFORE UPDATE ON contract_amendment_lines BEGIN SELECT RAISE(ABORT,'Contract limits immutable'); END;
CREATE TRIGGER IF NOT EXISTS contract_amendment_lines_no_delete BEFORE DELETE ON contract_amendment_lines BEGIN SELECT RAISE(ABORT,'Contract limits immutable'); END;
CREATE TRIGGER IF NOT EXISTS stage_contract_revisions_no_update BEFORE UPDATE ON stage_contract_revisions BEGIN SELECT RAISE(ABORT,'Stage revision immutable'); END;
CREATE TRIGGER IF NOT EXISTS stage_contract_revisions_no_delete BEFORE DELETE ON stage_contract_revisions BEGIN SELECT RAISE(ABORT,'Stage revision immutable'); END;
