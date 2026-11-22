CREATE TABLE IF NOT EXISTS goods_stage_executions(
 id TEXT PRIMARY KEY,stage_id TEXT NOT NULL UNIQUE REFERENCES goods_stages(id),effective_date TEXT NOT NULL,
 billing_group_id TEXT REFERENCES billing_groups(id),source_hash TEXT NOT NULL,created_by TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS goods_stage_invoices(
 invoice_id TEXT PRIMARY KEY REFERENCES trade_documents(id),execution_id TEXT NOT NULL REFERENCES goods_stage_executions(id)
);
CREATE TABLE IF NOT EXISTS goods_delivery_allocations(
 id TEXT PRIMARY KEY,execution_id TEXT NOT NULL REFERENCES goods_stage_executions(id),contract_line_id TEXT NOT NULL REFERENCES goods_contract_lines(id),
 delivery_line_id TEXT NOT NULL REFERENCES trade_lines(id),invoice_line_id TEXT UNIQUE REFERENCES trade_lines(id),
 quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0 AND typeof(quantity_milli)='integer'),
 net_minor INTEGER NOT NULL CHECK(net_minor>=0 AND typeof(net_minor)='integer'),tax_minor INTEGER NOT NULL CHECK(tax_minor>=0 AND typeof(tax_minor)='integer'),
 cost_minor INTEGER NOT NULL CHECK(cost_minor>=0 AND typeof(cost_minor)='integer'),contract_quantity_before INTEGER NOT NULL CHECK(contract_quantity_before>=0),delivery_quantity_before INTEGER NOT NULL CHECK(delivery_quantity_before>=0),
 UNIQUE(execution_id,delivery_line_id)
);
CREATE TABLE IF NOT EXISTS goods_execution_voids(
 execution_id TEXT PRIMARY KEY REFERENCES goods_stage_executions(id),effective_date TEXT NOT NULL,reason TEXT NOT NULL,created_by TEXT NOT NULL REFERENCES users(id),created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS goods_advances(
 advance_id TEXT PRIMARY KEY REFERENCES trade_documents(id),stage_id TEXT NOT NULL REFERENCES goods_stages(id)
);
CREATE TRIGGER IF NOT EXISTS goods_exec_no_update BEFORE UPDATE ON goods_stage_executions BEGIN SELECT RAISE(ABORT,'Goods execution immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_exec_no_delete BEFORE DELETE ON goods_stage_executions BEGIN SELECT RAISE(ABORT,'Goods execution immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_inv_no_update BEFORE UPDATE ON goods_stage_invoices BEGIN SELECT RAISE(ABORT,'Goods invoice link immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_inv_no_delete BEFORE DELETE ON goods_stage_invoices BEGIN SELECT RAISE(ABORT,'Goods invoice link immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_alloc_no_update BEFORE UPDATE ON goods_delivery_allocations BEGIN SELECT RAISE(ABORT,'Goods allocation immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_alloc_no_delete BEFORE DELETE ON goods_delivery_allocations BEGIN SELECT RAISE(ABORT,'Goods allocation immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_void_no_update BEFORE UPDATE ON goods_execution_voids BEGIN SELECT RAISE(ABORT,'Goods void immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_void_no_delete BEFORE DELETE ON goods_execution_voids BEGIN SELECT RAISE(ABORT,'Goods void immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_dp_no_update BEFORE UPDATE ON goods_advances BEGIN SELECT RAISE(ABORT,'Goods advance link immutable'); END;
CREATE TRIGGER IF NOT EXISTS goods_dp_no_delete BEFORE DELETE ON goods_advances BEGIN SELECT RAISE(ABORT,'Goods advance link immutable'); END;
