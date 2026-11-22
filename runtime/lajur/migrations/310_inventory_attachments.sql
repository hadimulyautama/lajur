CREATE TABLE IF NOT EXISTS attachment_inventory_targets(
 attachment_id TEXT PRIMARY KEY REFERENCES attachments(id),
 operation_id TEXT NOT NULL REFERENCES inventory_operations(id)
);
CREATE INDEX IF NOT EXISTS attachment_inventory_target ON attachment_inventory_targets(operation_id);
CREATE TRIGGER IF NOT EXISTS attachment_inventory_no_update BEFORE UPDATE ON attachment_inventory_targets BEGIN SELECT RAISE(ABORT,'Inventory attachment target immutable'); END;
CREATE TRIGGER IF NOT EXISTS attachment_inventory_no_delete BEFORE DELETE ON attachment_inventory_targets BEGIN SELECT RAISE(ABORT,'Inventory attachment target immutable'); END;
