CREATE TABLE IF NOT EXISTS approval_policy_versions(
 id TEXT PRIMARY KEY, revision INTEGER NOT NULL UNIQUE CHECK(revision>0),
 enabled INTEGER NOT NULL CHECK(enabled IN (0,1)), rules_json TEXT NOT NULL,
 reason TEXT NOT NULL, created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS approval_requests(
 id TEXT PRIMARY KEY, requester_id TEXT NOT NULL REFERENCES users(id),
 requester_authority_hash TEXT NOT NULL, policy_id TEXT NOT NULL REFERENCES approval_policy_versions(id),
 command_json TEXT NOT NULL, command_hash TEXT NOT NULL, dependency_hash TEXT NOT NULL,
 effects_hash TEXT NOT NULL, amount_minor INTEGER NOT NULL CHECK(amount_minor>0),
 rule_json TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS approval_request_keys(
 actor_id TEXT NOT NULL REFERENCES users(id), key TEXT NOT NULL,
 command_hash TEXT NOT NULL, request_id TEXT NOT NULL REFERENCES approval_requests(id),
 PRIMARY KEY(actor_id,key)
);
CREATE TABLE IF NOT EXISTS approval_decisions(
 id TEXT PRIMARY KEY, request_id TEXT NOT NULL REFERENCES approval_requests(id),
 step INTEGER NOT NULL CHECK(step>=0), actor_id TEXT NOT NULL REFERENCES users(id),
 role_id TEXT NOT NULL, authority_hash TEXT NOT NULL,
 decision TEXT NOT NULL CHECK(decision IN ('approve','reject','cancel')),
 reason TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS approval_executions(
 request_id TEXT PRIMARY KEY REFERENCES approval_requests(id),
 executed_by TEXT NOT NULL REFERENCES users(id), result_json TEXT NOT NULL,
 created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS approval_request_order ON approval_requests(created_at DESC,id);
CREATE INDEX IF NOT EXISTS approval_decision_order ON approval_decisions(request_id,created_at,id);
CREATE TRIGGER IF NOT EXISTS approval_policy_no_update BEFORE UPDATE ON approval_policy_versions BEGIN SELECT RAISE(ABORT,'Kebijakan approval immutable'); END;
CREATE TRIGGER IF NOT EXISTS approval_policy_no_delete BEFORE DELETE ON approval_policy_versions BEGIN SELECT RAISE(ABORT,'Histori kebijakan approval tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS approval_request_no_update BEFORE UPDATE ON approval_requests BEGIN SELECT RAISE(ABORT,'Payload approval immutable'); END;
CREATE TRIGGER IF NOT EXISTS approval_request_no_delete BEFORE DELETE ON approval_requests BEGIN SELECT RAISE(ABORT,'Permintaan approval tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS approval_key_no_update BEFORE UPDATE ON approval_request_keys BEGIN SELECT RAISE(ABORT,'Kunci approval immutable'); END;
CREATE TRIGGER IF NOT EXISTS approval_key_no_delete BEFORE DELETE ON approval_request_keys BEGIN SELECT RAISE(ABORT,'Kunci approval tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS approval_decision_no_update BEFORE UPDATE ON approval_decisions BEGIN SELECT RAISE(ABORT,'Keputusan approval immutable'); END;
CREATE TRIGGER IF NOT EXISTS approval_decision_no_delete BEFORE DELETE ON approval_decisions BEGIN SELECT RAISE(ABORT,'Keputusan approval tidak dihapus'); END;
CREATE TRIGGER IF NOT EXISTS approval_execution_no_update BEFORE UPDATE ON approval_executions BEGIN SELECT RAISE(ABORT,'Posting approval immutable'); END;
CREATE TRIGGER IF NOT EXISTS approval_execution_no_delete BEFORE DELETE ON approval_executions BEGIN SELECT RAISE(ABORT,'Histori posting approval tidak dihapus'); END;
