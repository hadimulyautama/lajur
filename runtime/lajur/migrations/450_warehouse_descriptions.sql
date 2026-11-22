CREATE TABLE IF NOT EXISTS inventory_warehouse_descriptions(
 warehouse_id TEXT PRIMARY KEY REFERENCES inventory_warehouses(id),
 description TEXT NOT NULL CHECK(length(description)<=2000)
);
