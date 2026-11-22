CREATE TABLE IF NOT EXISTS goods_amendments(
 id TEXT PRIMARY KEY,parent_contract_id TEXT NOT NULL UNIQUE REFERENCES goods_contracts(id),successor_contract_id TEXT UNIQUE REFERENCES goods_contracts(id),
 effective_date TEXT NOT NULL,reason TEXT NOT NULL,source_hash TEXT NOT NULL,snapshot_json TEXT NOT NULL,created_by TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL,
 CHECK(successor_contract_id IS NULL OR successor_contract_id<>parent_contract_id)
);
CREATE TABLE IF NOT EXISTS goods_agreement_events(
 id TEXT PRIMARY KEY,root_contract_id TEXT NOT NULL REFERENCES goods_contracts(id),sequence INTEGER NOT NULL CHECK(sequence>0),
 kind TEXT NOT NULL CHECK(kind IN('close','cancel','reopen')),effective_date TEXT NOT NULL,reason TEXT NOT NULL,snapshot_json TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL,UNIQUE(root_contract_id,sequence)
);
CREATE TABLE IF NOT EXISTS goods_fulfillment_limits(
 id TEXT PRIMARY KEY,contract_line_id TEXT NOT NULL REFERENCES goods_contract_lines(id),amendment_id TEXT REFERENCES goods_amendments(id),
 event_id TEXT REFERENCES goods_agreement_events(id),quantity_milli INTEGER NOT NULL CHECK(quantity_milli>=0 AND typeof(quantity_milli)='integer'),
 CHECK((amendment_id IS NOT NULL AND event_id IS NULL) OR (amendment_id IS NULL AND event_id IS NOT NULL)),UNIQUE(contract_line_id,amendment_id),UNIQUE(contract_line_id,event_id)
);
CREATE TRIGGER IF NOT EXISTS goods_amend_no_update BEFORE UPDATE ON goods_amendments BEGIN SELECT RAISE(ABORT,'Goods amendment immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_amend_no_delete BEFORE DELETE ON goods_amendments BEGIN SELECT RAISE(ABORT,'Goods amendment immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_limit_no_update BEFORE UPDATE ON goods_fulfillment_limits BEGIN SELECT RAISE(ABORT,'Goods limit immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_limit_no_delete BEFORE DELETE ON goods_fulfillment_limits BEGIN SELECT RAISE(ABORT,'Goods limit immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_event_no_update BEFORE UPDATE ON goods_agreement_events BEGIN SELECT RAISE(ABORT,'Goods agreement event immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_event_no_delete BEFORE DELETE ON goods_agreement_events BEGIN SELECT RAISE(ABORT,'Goods agreement event immutable'); END;
