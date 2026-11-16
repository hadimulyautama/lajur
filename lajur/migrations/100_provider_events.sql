CREATE TABLE IF NOT EXISTS provider_settings(
 provider TEXT PRIMARY KEY CHECK(provider IN ('payment_connect','gateway','e_meterai')),
 simulation_enabled INTEGER NOT NULL DEFAULT 1 CHECK(simulation_enabled IN (0,1)),
 live_enabled INTEGER NOT NULL DEFAULT 0 CHECK(live_enabled=0), mode TEXT NOT NULL DEFAULT 'synthetic' CHECK(mode='synthetic'),
 revision INTEGER NOT NULL DEFAULT 0, updated_at TEXT NOT NULL
);
INSERT OR IGNORE INTO provider_settings VALUES('payment_connect',1,0,'synthetic',0,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO provider_settings VALUES('gateway',1,0,'synthetic',0,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
INSERT OR IGNORE INTO provider_settings VALUES('e_meterai',1,0,'synthetic',0,strftime('%Y-%m-%dT%H:%M:%SZ','now'));
CREATE TABLE IF NOT EXISTS provider_setting_versions(
 id TEXT PRIMARY KEY, provider TEXT NOT NULL REFERENCES provider_settings(provider), revision INTEGER NOT NULL,
 simulation_enabled INTEGER NOT NULL, actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL,
 UNIQUE(provider,revision)
);
CREATE TABLE IF NOT EXISTS provider_events(
 id TEXT PRIMARY KEY, provider TEXT NOT NULL REFERENCES provider_settings(provider),
 kind TEXT NOT NULL CHECK(kind IN ('payment','settlement','settlement_reversal','stamp')),
 source_id TEXT NOT NULL, effective_date TEXT NOT NULL, initial_status TEXT NOT NULL,
 amount_minor INTEGER NOT NULL CHECK(amount_minor>=0 AND amount_minor<=100000000000000),
 fee_minor INTEGER NOT NULL CHECK(fee_minor>=0), net_minor INTEGER NOT NULL CHECK(net_minor>=0),
 reference TEXT NOT NULL, trade_document_id TEXT REFERENCES trade_documents(id), document_id TEXT REFERENCES documents(id),
 payload_json TEXT NOT NULL, mode TEXT NOT NULL CHECK(mode='synthetic'),
 actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL, UNIQUE(provider,kind,source_id)
);
CREATE TABLE IF NOT EXISTS provider_requests(
 provider TEXT NOT NULL REFERENCES provider_settings(provider), kind TEXT NOT NULL, source_id TEXT NOT NULL,
 request_hash TEXT NOT NULL, event_id TEXT NOT NULL UNIQUE REFERENCES provider_events(id),
 PRIMARY KEY(provider,kind,source_id)
);
CREATE TABLE IF NOT EXISTS provider_transitions(
 id TEXT PRIMARY KEY, event_id TEXT NOT NULL REFERENCES provider_events(id), previous_status TEXT NOT NULL,
 next_status TEXT NOT NULL CHECK(next_status IN ('paid','failed','cancelled')),
 effective_date TEXT NOT NULL, description TEXT NOT NULL, actor_id TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS provider_settlements(
 event_id TEXT PRIMARY KEY REFERENCES provider_events(id), ledger_document_id TEXT UNIQUE REFERENCES documents(id),
 bank_account_id TEXT REFERENCES accounts(id), post_mock INTEGER NOT NULL CHECK(post_mock IN (0,1)),
 CHECK((post_mock=1 AND ledger_document_id IS NOT NULL AND bank_account_id IS NOT NULL) OR (post_mock=0 AND ledger_document_id IS NULL))
);
CREATE TABLE IF NOT EXISTS provider_settlement_allocations(
 payment_event_id TEXT PRIMARY KEY REFERENCES provider_events(id), settlement_event_id TEXT NOT NULL REFERENCES provider_settlements(event_id),
 amount_minor INTEGER NOT NULL CHECK(amount_minor>0)
);
CREATE TABLE IF NOT EXISTS provider_settlement_reversals(
 settlement_event_id TEXT PRIMARY KEY REFERENCES provider_settlements(event_id),
 event_id TEXT NOT NULL UNIQUE REFERENCES provider_events(id), ledger_document_id TEXT UNIQUE REFERENCES documents(id),
 effective_date TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS provider_event_no_update BEFORE UPDATE ON provider_events BEGIN SELECT RAISE(ABORT,'Event simulasi provider immutable'); END;
CREATE TRIGGER IF NOT EXISTS provider_event_no_delete BEFORE DELETE ON provider_events BEGIN SELECT RAISE(ABORT,'Histori simulasi provider tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS provider_transition_no_update BEFORE UPDATE ON provider_transitions BEGIN SELECT RAISE(ABORT,'Transisi simulasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS provider_transition_no_delete BEFORE DELETE ON provider_transitions BEGIN SELECT RAISE(ABORT,'Histori transisi simulasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS provider_settlement_no_update BEFORE UPDATE ON provider_settlements BEGIN SELECT RAISE(ABORT,'Settlement simulasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS provider_settlement_no_delete BEFORE DELETE ON provider_settlements BEGIN SELECT RAISE(ABORT,'Histori settlement simulasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS provider_allocation_no_update BEFORE UPDATE ON provider_settlement_allocations BEGIN SELECT RAISE(ABORT,'Alokasi simulasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS provider_allocation_no_delete BEFORE DELETE ON provider_settlement_allocations BEGIN SELECT RAISE(ABORT,'Histori alokasi simulasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS provider_reverse_no_update BEFORE UPDATE ON provider_settlement_reversals BEGIN SELECT RAISE(ABORT,'Pembalik simulasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS provider_reverse_no_delete BEFORE DELETE ON provider_settlement_reversals BEGIN SELECT RAISE(ABORT,'Histori pembalik simulasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS provider_setting_version_no_update BEFORE UPDATE ON provider_setting_versions BEGIN SELECT RAISE(ABORT,'Versi simulasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS provider_setting_version_no_delete BEFORE DELETE ON provider_setting_versions BEGIN SELECT RAISE(ABORT,'Histori konfigurasi simulasi immutable'); END;
CREATE TRIGGER IF NOT EXISTS provider_managed_document_void BEFORE UPDATE OF status ON documents
WHEN OLD.status='posted' AND NEW.status='void' AND EXISTS(SELECT 1 FROM provider_settlements s WHERE s.ledger_document_id=OLD.id)
 AND NOT EXISTS(SELECT 1 FROM provider_settlement_reversals r JOIN provider_settlements s ON s.event_id=r.settlement_event_id WHERE s.ledger_document_id=OLD.id AND r.ledger_document_id=NEW.reversed_by)
BEGIN SELECT RAISE(ABORT,'Gunakan pembalik settlement simulasi provider'); END;
