CREATE INDEX IF NOT EXISTS history_documents_order ON documents(effective_date DESC,created_at DESC,id DESC);
CREATE INDEX IF NOT EXISTS history_documents_contact ON documents(contact_id,effective_date DESC,created_at DESC,id DESC);
CREATE INDEX IF NOT EXISTS history_trade_order ON trade_documents(side,kind,effective_date DESC,created_at DESC,id DESC);
CREATE INDEX IF NOT EXISTS history_trade_contact ON trade_documents(contact_id,side,effective_date DESC,created_at DESC,id DESC);
CREATE INDEX IF NOT EXISTS history_accounts_name ON accounts(name,id);
CREATE INDEX IF NOT EXISTS history_contacts_name ON contacts(name,id);
CREATE INDEX IF NOT EXISTS history_products_name ON products(name,id);
CREATE INDEX IF NOT EXISTS history_racks_name ON inventory_racks(name,id);
CREATE INDEX IF NOT EXISTS history_groups_name ON contact_groups(name,id);
