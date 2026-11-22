CREATE TABLE IF NOT EXISTS inventory_warehouses(
 id TEXT PRIMARY KEY, code TEXT NOT NULL UNIQUE, name TEXT NOT NULL, address TEXT NOT NULL DEFAULT '',
 active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inventory_racks(
 id TEXT PRIMARY KEY, warehouse_id TEXT NOT NULL REFERENCES inventory_warehouses(id),
 code TEXT NOT NULL, name TEXT NOT NULL, created_at TEXT NOT NULL,
 UNIQUE(warehouse_id,code)
);
CREATE TABLE IF NOT EXISTS inventory_items(
 product_id TEXT PRIMARY KEY REFERENCES products(id), inventory_account_id TEXT NOT NULL REFERENCES accounts(id),
 cogs_account_id TEXT NOT NULL REFERENCES accounts(id),
 minimum_quantity_milli INTEGER NOT NULL DEFAULT 0 CHECK(typeof(minimum_quantity_milli)='integer' AND minimum_quantity_milli>=0),
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inventory_balances(
 product_id TEXT NOT NULL REFERENCES inventory_items(product_id), warehouse_id TEXT NOT NULL REFERENCES inventory_warehouses(id),
 quantity_milli INTEGER NOT NULL DEFAULT 0 CHECK(typeof(quantity_milli)='integer' AND quantity_milli>=0),
 value_minor INTEGER NOT NULL DEFAULT 0 CHECK(typeof(value_minor)='integer' AND value_minor>=0),
 last_effective_date TEXT,
 PRIMARY KEY(product_id,warehouse_id), CHECK(quantity_milli>0 OR value_minor=0)
);
CREATE TABLE IF NOT EXISTS inventory_operations(
 id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('adjustment','transfer','reversal','manufacture','conversion','material_issue','material_return')),
 effective_date TEXT NOT NULL, description TEXT NOT NULL,
 journal_document_id TEXT UNIQUE REFERENCES documents(id), state TEXT NOT NULL CHECK(state IN ('draft','posted')),
 reversal_of TEXT UNIQUE REFERENCES inventory_operations(id),
 created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inventory_movements(
 id TEXT PRIMARY KEY, product_id TEXT NOT NULL REFERENCES inventory_items(product_id),
 warehouse_id TEXT NOT NULL REFERENCES inventory_warehouses(id),
 document_id TEXT REFERENCES documents(id), operation_id TEXT REFERENCES inventory_operations(id),
 direction TEXT NOT NULL CHECK(direction IN ('in','out')),
 quantity_milli INTEGER NOT NULL CHECK(typeof(quantity_milli)='integer' AND quantity_milli>0),
 value_minor INTEGER NOT NULL CHECK(typeof(value_minor)='integer' AND value_minor>=0),
 quantity_after_milli INTEGER NOT NULL CHECK(typeof(quantity_after_milli)='integer' AND quantity_after_milli>=0),
 value_after_minor INTEGER NOT NULL CHECK(typeof(value_after_minor)='integer' AND value_after_minor>=0),
 effective_date TEXT NOT NULL, line_key TEXT NOT NULL, created_at TEXT NOT NULL,
 CHECK((document_id IS NOT NULL AND operation_id IS NULL) OR (document_id IS NULL AND operation_id IS NOT NULL)),
 CHECK(quantity_after_milli>0 OR value_after_minor=0)
);
CREATE UNIQUE INDEX IF NOT EXISTS inventory_document_line ON inventory_movements(document_id,line_key,direction) WHERE document_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS inventory_operation_line ON inventory_movements(operation_id,line_key,direction) WHERE operation_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS inventory_movement_period ON inventory_movements(product_id,warehouse_id,effective_date);
CREATE TRIGGER IF NOT EXISTS inventory_movement_no_update BEFORE UPDATE ON inventory_movements
BEGIN SELECT RAISE(ABORT,'Mutasi stok immutable; gunakan pembalik'); END;
CREATE TRIGGER IF NOT EXISTS inventory_movement_no_delete BEFORE DELETE ON inventory_movements
BEGIN SELECT RAISE(ABORT,'Mutasi stok tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_operation_no_update BEFORE UPDATE ON inventory_operations WHEN OLD.state='posted'
BEGIN SELECT RAISE(ABORT,'Operasi stok posted immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_operation_no_delete BEFORE DELETE ON inventory_operations WHEN OLD.state='posted'
BEGIN SELECT RAISE(ABORT,'Operasi stok posted tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_item_mapping_locked BEFORE UPDATE OF inventory_account_id,cogs_account_id ON inventory_items
WHEN EXISTS(SELECT 1 FROM inventory_movements WHERE product_id=OLD.product_id)
BEGIN SELECT RAISE(ABORT,'Mapping akun stok yang telah digunakan terkunci'); END;
CREATE TABLE IF NOT EXISTS inventory_unit_conversions(
 id TEXT PRIMARY KEY, product_id TEXT NOT NULL REFERENCES products(id), unit_name TEXT NOT NULL,
 numerator INTEGER NOT NULL CHECK(numerator>0), denominator INTEGER NOT NULL CHECK(denominator>0),
 created_at TEXT NOT NULL, UNIQUE(product_id,unit_name)
);
CREATE TABLE IF NOT EXISTS inventory_boms(
 id TEXT PRIMARY KEY, output_product_id TEXT NOT NULL REFERENCES inventory_items(product_id), name TEXT NOT NULL,
 output_quantity_milli INTEGER NOT NULL CHECK(output_quantity_milli>0), created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inventory_bom_lines(
 id TEXT PRIMARY KEY, bom_id TEXT NOT NULL REFERENCES inventory_boms(id),
 product_id TEXT NOT NULL REFERENCES inventory_items(product_id), quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0),
 UNIQUE(bom_id,product_id)
);
CREATE TABLE IF NOT EXISTS inventory_production_plans(
 id TEXT PRIMARY KEY, bom_id TEXT NOT NULL REFERENCES inventory_boms(id), name TEXT NOT NULL,
 planned_date TEXT NOT NULL, target_date TEXT NOT NULL, quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0),
 warehouse_id TEXT NOT NULL REFERENCES inventory_warehouses(id), note TEXT NOT NULL,
 operation_id TEXT UNIQUE REFERENCES inventory_operations(id), created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inventory_production_batches(
 operation_id TEXT PRIMARY KEY REFERENCES inventory_operations(id), bom_id TEXT NOT NULL REFERENCES inventory_boms(id),
 output_quantity_milli INTEGER NOT NULL CHECK(output_quantity_milli>0), extra_cost_minor INTEGER NOT NULL CHECK(extra_cost_minor>=0),
 extra_cost_account_id TEXT REFERENCES accounts(id)
);
CREATE TRIGGER IF NOT EXISTS inventory_bom_line_no_update BEFORE UPDATE ON inventory_bom_lines
BEGIN SELECT RAISE(ABORT,'Formula produksi berversi; buat formula baru'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bom_line_no_delete BEFORE DELETE ON inventory_bom_lines
BEGIN SELECT RAISE(ABORT,'Formula produksi berversi; buat formula baru'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bom_no_update BEFORE UPDATE ON inventory_boms
BEGIN SELECT RAISE(ABORT,'Formula produksi berversi; buat formula baru'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bom_no_delete BEFORE DELETE ON inventory_boms
BEGIN SELECT RAISE(ABORT,'Formula produksi tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_unit_conversion_no_update BEFORE UPDATE ON inventory_unit_conversions
BEGIN SELECT RAISE(ABORT,'Faktor satuan immutable; buat nama satuan baru'); END;
CREATE TRIGGER IF NOT EXISTS inventory_unit_conversion_no_delete BEFORE DELETE ON inventory_unit_conversions
BEGIN SELECT RAISE(ABORT,'Faktor satuan tidak dapat dihapus'); END;
CREATE TABLE IF NOT EXISTS inventory_material_requests(
 id TEXT PRIMARY KEY, name TEXT NOT NULL, effective_date TEXT NOT NULL,
 warehouse_id TEXT NOT NULL REFERENCES inventory_warehouses(id), description TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inventory_material_request_lines(
 id TEXT PRIMARY KEY, request_id TEXT NOT NULL REFERENCES inventory_material_requests(id),
 product_id TEXT NOT NULL REFERENCES inventory_items(product_id),
 quantity_milli INTEGER NOT NULL CHECK(typeof(quantity_milli)='integer' AND quantity_milli>0),
 UNIQUE(request_id,product_id)
);
CREATE TABLE IF NOT EXISTS inventory_material_request_tags(
 request_id TEXT NOT NULL REFERENCES inventory_material_requests(id), tag_id TEXT NOT NULL REFERENCES configuration_records(id),
 name_snapshot TEXT NOT NULL, PRIMARY KEY(request_id,tag_id)
);
CREATE TABLE IF NOT EXISTS inventory_material_issues(
 operation_id TEXT PRIMARY KEY REFERENCES inventory_operations(id), request_id TEXT NOT NULL REFERENCES inventory_material_requests(id),
 offset_account_id TEXT NOT NULL REFERENCES accounts(id)
);
CREATE TABLE IF NOT EXISTS inventory_material_issue_lines(
 id TEXT PRIMARY KEY, operation_id TEXT NOT NULL REFERENCES inventory_material_issues(operation_id),
 request_line_id TEXT NOT NULL REFERENCES inventory_material_request_lines(id), product_id TEXT NOT NULL REFERENCES inventory_items(product_id),
 warehouse_id TEXT NOT NULL REFERENCES inventory_warehouses(id), quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0),
 cost_minor INTEGER NOT NULL CHECK(cost_minor>=0), movement_id TEXT NOT NULL UNIQUE REFERENCES inventory_movements(id),
 UNIQUE(operation_id,request_line_id)
);
CREATE TABLE IF NOT EXISTS inventory_material_returns(
 operation_id TEXT PRIMARY KEY REFERENCES inventory_operations(id), issue_operation_id TEXT NOT NULL REFERENCES inventory_material_issues(operation_id)
);
CREATE TABLE IF NOT EXISTS inventory_material_return_lines(
 id TEXT PRIMARY KEY, operation_id TEXT NOT NULL REFERENCES inventory_material_returns(operation_id),
 issue_line_id TEXT NOT NULL REFERENCES inventory_material_issue_lines(id),
 quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0), cost_minor INTEGER NOT NULL CHECK(cost_minor>=0),
 movement_id TEXT NOT NULL UNIQUE REFERENCES inventory_movements(id), UNIQUE(operation_id,issue_line_id)
);
CREATE TABLE IF NOT EXISTS inventory_material_issue_tags(
 operation_id TEXT NOT NULL REFERENCES inventory_material_issues(operation_id), tag_id TEXT NOT NULL REFERENCES configuration_records(id),
 name_snapshot TEXT NOT NULL, PRIMARY KEY(operation_id,tag_id)
);
CREATE TABLE IF NOT EXISTS inventory_bundle_versions(
 id TEXT PRIMARY KEY, product_id TEXT NOT NULL REFERENCES products(id), version INTEGER NOT NULL CHECK(version>0),
 name TEXT NOT NULL, quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0), effective_from TEXT NOT NULL,
 created_by TEXT NOT NULL REFERENCES users(id), created_at TEXT NOT NULL, UNIQUE(product_id,version)
);
CREATE TABLE IF NOT EXISTS inventory_bundle_components(
 id TEXT PRIMARY KEY, version_id TEXT NOT NULL REFERENCES inventory_bundle_versions(id),
 product_id TEXT NOT NULL REFERENCES products(id), quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0), UNIQUE(version_id,product_id)
);
CREATE TABLE IF NOT EXISTS inventory_bundle_issues(
 id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id), line_key TEXT NOT NULL,
 product_id TEXT NOT NULL REFERENCES products(id), warehouse_id TEXT NOT NULL REFERENCES inventory_warehouses(id),
 quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0), effective_date TEXT NOT NULL,
 bundle_version_id TEXT NOT NULL REFERENCES inventory_bundle_versions(id), total_cost_minor INTEGER NOT NULL CHECK(total_cost_minor>=0),
 created_at TEXT NOT NULL, UNIQUE(document_id,line_key)
);
CREATE TABLE IF NOT EXISTS inventory_bundle_issue_lines(
 id TEXT PRIMARY KEY, issue_id TEXT NOT NULL REFERENCES inventory_bundle_issues(id),
 product_id TEXT NOT NULL REFERENCES inventory_items(product_id), quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0),
 cost_minor INTEGER NOT NULL CHECK(cost_minor>=0), inventory_account_id TEXT NOT NULL REFERENCES accounts(id),
 cogs_account_id TEXT NOT NULL REFERENCES accounts(id), movement_id TEXT NOT NULL UNIQUE REFERENCES inventory_movements(id),
 UNIQUE(issue_id,product_id)
);
CREATE TABLE IF NOT EXISTS inventory_bundle_issue_versions(
 issue_id TEXT NOT NULL REFERENCES inventory_bundle_issues(id), product_id TEXT NOT NULL REFERENCES products(id),
 version_id TEXT NOT NULL REFERENCES inventory_bundle_versions(id), PRIMARY KEY(issue_id,product_id)
);
CREATE TABLE IF NOT EXISTS inventory_bundle_returns(
 id TEXT PRIMARY KEY, issue_id TEXT NOT NULL REFERENCES inventory_bundle_issues(id), document_id TEXT NOT NULL REFERENCES documents(id),
 line_key TEXT NOT NULL, quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0), total_cost_minor INTEGER NOT NULL CHECK(total_cost_minor>=0),
 effective_date TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(document_id,line_key)
);
CREATE TABLE IF NOT EXISTS inventory_bundle_return_lines(
 id TEXT PRIMARY KEY, return_id TEXT NOT NULL REFERENCES inventory_bundle_returns(id),
 issue_line_id TEXT NOT NULL REFERENCES inventory_bundle_issue_lines(id), product_id TEXT NOT NULL REFERENCES inventory_items(product_id),
 quantity_milli INTEGER NOT NULL CHECK(quantity_milli>0), cost_minor INTEGER NOT NULL CHECK(cost_minor>=0),
 inventory_account_id TEXT NOT NULL REFERENCES accounts(id), cogs_account_id TEXT NOT NULL REFERENCES accounts(id),
 movement_id TEXT NOT NULL UNIQUE REFERENCES inventory_movements(id), UNIQUE(return_id,issue_line_id)
);
CREATE TABLE IF NOT EXISTS inventory_bundle_return_reversals(
 id TEXT PRIMARY KEY, return_id TEXT NOT NULL UNIQUE REFERENCES inventory_bundle_returns(id),
 document_id TEXT NOT NULL REFERENCES documents(id), line_key TEXT NOT NULL, effective_date TEXT NOT NULL,
 created_at TEXT NOT NULL, UNIQUE(document_id,line_key)
);
CREATE TRIGGER IF NOT EXISTS inventory_material_request_no_update BEFORE UPDATE ON inventory_material_requests BEGIN SELECT RAISE(ABORT,'Permintaan material immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_material_request_no_delete BEFORE DELETE ON inventory_material_requests BEGIN SELECT RAISE(ABORT,'Permintaan material tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_material_request_line_no_update BEFORE UPDATE ON inventory_material_request_lines BEGIN SELECT RAISE(ABORT,'Baris permintaan material immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_material_request_line_no_delete BEFORE DELETE ON inventory_material_request_lines BEGIN SELECT RAISE(ABORT,'Baris permintaan material tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_material_issue_line_no_update BEFORE UPDATE ON inventory_material_issue_lines BEGIN SELECT RAISE(ABORT,'Baris pengeluaran material immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_material_issue_line_no_delete BEFORE DELETE ON inventory_material_issue_lines BEGIN SELECT RAISE(ABORT,'Baris pengeluaran material tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_material_return_line_no_update BEFORE UPDATE ON inventory_material_return_lines BEGIN SELECT RAISE(ABORT,'Baris pengembalian material immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_material_return_line_no_delete BEFORE DELETE ON inventory_material_return_lines BEGIN SELECT RAISE(ABORT,'Baris pengembalian material tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_version_no_update BEFORE UPDATE ON inventory_bundle_versions BEGIN SELECT RAISE(ABORT,'Komposisi paket berversi dan immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_version_no_delete BEFORE DELETE ON inventory_bundle_versions BEGIN SELECT RAISE(ABORT,'Komposisi paket tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_component_no_update BEFORE UPDATE ON inventory_bundle_components BEGIN SELECT RAISE(ABORT,'Komposisi paket berversi dan immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_component_no_delete BEFORE DELETE ON inventory_bundle_components BEGIN SELECT RAISE(ABORT,'Komposisi paket tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_issue_no_update BEFORE UPDATE ON inventory_bundle_issues BEGIN SELECT RAISE(ABORT,'Pemakaian paket immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_issue_no_delete BEFORE DELETE ON inventory_bundle_issues BEGIN SELECT RAISE(ABORT,'Pemakaian paket tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_issue_line_no_update BEFORE UPDATE ON inventory_bundle_issue_lines BEGIN SELECT RAISE(ABORT,'Biaya komponen paket immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_issue_line_no_delete BEFORE DELETE ON inventory_bundle_issue_lines BEGIN SELECT RAISE(ABORT,'Biaya komponen paket tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_return_no_update BEFORE UPDATE ON inventory_bundle_returns BEGIN SELECT RAISE(ABORT,'Retur paket immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_return_no_delete BEFORE DELETE ON inventory_bundle_returns BEGIN SELECT RAISE(ABORT,'Retur paket tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_return_line_no_update BEFORE UPDATE ON inventory_bundle_return_lines BEGIN SELECT RAISE(ABORT,'Biaya retur komponen paket immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_return_line_no_delete BEFORE DELETE ON inventory_bundle_return_lines BEGIN SELECT RAISE(ABORT,'Biaya retur komponen paket tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_material_issue_no_update BEFORE UPDATE ON inventory_material_issues BEGIN SELECT RAISE(ABORT,'Pengeluaran material immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_material_issue_no_delete BEFORE DELETE ON inventory_material_issues BEGIN SELECT RAISE(ABORT,'Pengeluaran material tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_material_return_no_update BEFORE UPDATE ON inventory_material_returns BEGIN SELECT RAISE(ABORT,'Pengembalian material immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_material_return_no_delete BEFORE DELETE ON inventory_material_returns BEGIN SELECT RAISE(ABORT,'Pengembalian material tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_material_request_tag_no_update BEFORE UPDATE ON inventory_material_request_tags BEGIN SELECT RAISE(ABORT,'Snapshot tag material immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_material_request_tag_no_delete BEFORE DELETE ON inventory_material_request_tags BEGIN SELECT RAISE(ABORT,'Snapshot tag material tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_material_issue_tag_no_update BEFORE UPDATE ON inventory_material_issue_tags BEGIN SELECT RAISE(ABORT,'Snapshot tag material immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_material_issue_tag_no_delete BEFORE DELETE ON inventory_material_issue_tags BEGIN SELECT RAISE(ABORT,'Snapshot tag material tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_issue_version_no_update BEFORE UPDATE ON inventory_bundle_issue_versions BEGIN SELECT RAISE(ABORT,'Snapshot versi paket immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_issue_version_no_delete BEFORE DELETE ON inventory_bundle_issue_versions BEGIN SELECT RAISE(ABORT,'Snapshot versi paket tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_return_reversal_no_update BEFORE UPDATE ON inventory_bundle_return_reversals BEGIN SELECT RAISE(ABORT,'Pembalik retur paket immutable'); END;
CREATE TRIGGER IF NOT EXISTS inventory_bundle_return_reversal_no_delete BEFORE DELETE ON inventory_bundle_return_reversals BEGIN SELECT RAISE(ABORT,'Pembalik retur paket tidak dapat dihapus'); END;
