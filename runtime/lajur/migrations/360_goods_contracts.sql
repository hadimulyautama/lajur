CREATE TABLE IF NOT EXISTS goods_contracts(
 id TEXT PRIMARY KEY,number TEXT NOT NULL UNIQUE,order_id TEXT NOT NULL UNIQUE REFERENCES trade_documents(id),
 effective_date TEXT NOT NULL,description TEXT NOT NULL,company_snapshot_json TEXT NOT NULL,
 source_snapshot_json TEXT NOT NULL,created_by TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS goods_contract_lines(
 id TEXT PRIMARY KEY,contract_id TEXT NOT NULL REFERENCES goods_contracts(id),sequence INTEGER NOT NULL CHECK(sequence>0 AND typeof(sequence)='integer'),
 order_line_id TEXT NOT NULL UNIQUE REFERENCES trade_lines(id),product_id TEXT NOT NULL REFERENCES products(id),
 quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0 AND typeof(quantity_milli)='integer'),
 net_minor INTEGER NOT NULL CHECK(net_minor>=0 AND typeof(net_minor)='integer'),tax_minor INTEGER NOT NULL CHECK(tax_minor>=0 AND typeof(tax_minor)='integer'),
 snapshot_json TEXT NOT NULL,UNIQUE(contract_id,sequence)
);
CREATE TABLE IF NOT EXISTS goods_stages(
 id TEXT PRIMARY KEY,contract_id TEXT NOT NULL REFERENCES goods_contracts(id),sequence INTEGER NOT NULL CHECK(sequence>0 AND typeof(sequence)='integer'),
 kind TEXT NOT NULL CHECK(kind IN('dp','progress','final')),amount_minor INTEGER NOT NULL CHECK(amount_minor>=0 AND typeof(amount_minor)='integer'),
 due_date TEXT NOT NULL,description TEXT NOT NULL,created_by TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL,
 UNIQUE(contract_id,sequence),CHECK(amount_minor>0 OR kind='final')
);
CREATE TABLE IF NOT EXISTS goods_stage_cancellations(
 stage_id TEXT PRIMARY KEY REFERENCES goods_stages(id),effective_date TEXT NOT NULL,reason TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS goods_contract_no_update BEFORE UPDATE ON goods_contracts BEGIN SELECT RAISE(ABORT,'Goods contract immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_contract_no_delete BEFORE DELETE ON goods_contracts BEGIN SELECT RAISE(ABORT,'Goods contract immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_contract_line_no_update BEFORE UPDATE ON goods_contract_lines BEGIN SELECT RAISE(ABORT,'Goods contract line immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_contract_line_no_delete BEFORE DELETE ON goods_contract_lines BEGIN SELECT RAISE(ABORT,'Goods contract line immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_stage_no_update BEFORE UPDATE ON goods_stages BEGIN SELECT RAISE(ABORT,'Goods stage immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_stage_no_delete BEFORE DELETE ON goods_stages BEGIN SELECT RAISE(ABORT,'Goods stage immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_stage_cancel_no_update BEFORE UPDATE ON goods_stage_cancellations BEGIN SELECT RAISE(ABORT,'Goods cancellation immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_stage_cancel_no_delete BEFORE DELETE ON goods_stage_cancellations BEGIN SELECT RAISE(ABORT,'Goods cancellation immutable'); END;
