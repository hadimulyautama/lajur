CREATE TABLE IF NOT EXISTS integration_contract_runs(
 id TEXT PRIMARY KEY, adapter TEXT NOT NULL, source_key TEXT NOT NULL,
 schema_version TEXT NOT NULL CHECK(schema_version='lajur.integrations.v1'),
 request_sha256 TEXT NOT NULL, result_sha256 TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('simulated','rejected')),
 detail_code TEXT NOT NULL, result_json TEXT NOT NULL,
 external_sent INTEGER NOT NULL DEFAULT 0 CHECK(external_sent=0),
 actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL,
 UNIQUE(adapter,source_key)
);
CREATE TRIGGER IF NOT EXISTS integration_contract_run_no_update BEFORE UPDATE ON integration_contract_runs
BEGIN SELECT RAISE(ABORT,'Histori kontrak offline immutable'); END;
CREATE TRIGGER IF NOT EXISTS integration_contract_run_no_delete BEFORE DELETE ON integration_contract_runs
BEGIN SELECT RAISE(ABORT,'Histori kontrak offline tidak dapat dihapus'); END;
