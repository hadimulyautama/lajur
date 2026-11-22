-- Rebuildable name-uniqueness projection. Historical documents retain snapshots.
CREATE TABLE IF NOT EXISTS product_name_claims(
 name_key TEXT PRIMARY KEY,
 product_id TEXT NOT NULL UNIQUE REFERENCES products(id)
);
