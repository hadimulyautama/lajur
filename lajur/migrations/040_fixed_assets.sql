CREATE TABLE IF NOT EXISTS asset_profiles(
 asset_id TEXT PRIMARY KEY REFERENCES assets(id),
 status TEXT NOT NULL CHECK(status IN ('active','disposed')),
 asset_account_id TEXT NOT NULL REFERENCES accounts(id),
 accumulated_account_id TEXT NOT NULL REFERENCES accounts(id),
 expense_account_id TEXT NOT NULL REFERENCES accounts(id),
 registration_document_id TEXT NOT NULL UNIQUE REFERENCES documents(id),
 start_month TEXT NOT NULL,
 prior_through_month TEXT,
 prior_accumulated_minor INTEGER NOT NULL CHECK(prior_accumulated_minor>=0),
 life_months INTEGER NOT NULL CHECK(life_months>=0 AND life_months<=2400),
 posted_months INTEGER NOT NULL CHECK(posted_months>=0),
 monthly_minor INTEGER NOT NULL CHECK(monthly_minor>=0),
 next_month TEXT,
 last_event_date TEXT NOT NULL,
 created_at TEXT NOT NULL,
 CHECK(asset_account_id<>accumulated_account_id),
 CHECK(posted_months<=life_months)
);
CREATE TABLE IF NOT EXISTS asset_lifecycle_details(
 event_id TEXT PRIMARY KEY REFERENCES asset_events(id),
 period_month TEXT,
 description TEXT NOT NULL,
 metadata_json TEXT NOT NULL,
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS asset_depreciation_periods(
 asset_id TEXT NOT NULL REFERENCES assets(id),
 period_month TEXT NOT NULL,
 event_id TEXT NOT NULL UNIQUE REFERENCES asset_events(id),
 PRIMARY KEY(asset_id,period_month)
);
CREATE INDEX IF NOT EXISTS asset_events_history ON asset_events(asset_id,effective_date);
CREATE UNIQUE INDEX IF NOT EXISTS asset_event_posting_once ON asset_events(document_id) WHERE document_id IS NOT NULL;
CREATE TRIGGER IF NOT EXISTS immutable_asset_register_update BEFORE UPDATE ON assets
BEGIN SELECT RAISE(ABORT,'Registrasi aset immutable; gunakan peristiwa upgrade atau pelepasan'); END;
CREATE TRIGGER IF NOT EXISTS immutable_asset_register_delete BEFORE DELETE ON assets
BEGIN SELECT RAISE(ABORT,'Riwayat aset tidak dapat dihapus'); END;
CREATE TRIGGER IF NOT EXISTS immutable_asset_event_update BEFORE UPDATE ON asset_events
BEGIN SELECT RAISE(ABORT,'Peristiwa aset immutable'); END;
CREATE TRIGGER IF NOT EXISTS immutable_asset_event_delete BEFORE DELETE ON asset_events
BEGIN SELECT RAISE(ABORT,'Peristiwa aset immutable'); END;
CREATE TRIGGER IF NOT EXISTS immutable_asset_details_update BEFORE UPDATE ON asset_lifecycle_details
BEGIN SELECT RAISE(ABORT,'Rincian peristiwa aset immutable'); END;
CREATE TRIGGER IF NOT EXISTS immutable_asset_details_delete BEFORE DELETE ON asset_lifecycle_details
BEGIN SELECT RAISE(ABORT,'Rincian peristiwa aset immutable'); END;
CREATE TRIGGER IF NOT EXISTS immutable_asset_period_update BEFORE UPDATE ON asset_depreciation_periods
BEGIN SELECT RAISE(ABORT,'Periode penyusutan aset immutable'); END;
CREATE TRIGGER IF NOT EXISTS immutable_asset_period_delete BEFORE DELETE ON asset_depreciation_periods
BEGIN SELECT RAISE(ABORT,'Periode penyusutan aset immutable'); END;
CREATE TRIGGER IF NOT EXISTS immutable_asset_profile_mapping BEFORE UPDATE ON asset_profiles
WHEN OLD.asset_account_id IS NOT NEW.asset_account_id
 OR OLD.accumulated_account_id IS NOT NEW.accumulated_account_id
 OR OLD.expense_account_id IS NOT NEW.expense_account_id
 OR OLD.registration_document_id IS NOT NEW.registration_document_id
 OR OLD.start_month IS NOT NEW.start_month
 OR OLD.prior_through_month IS NOT NEW.prior_through_month
 OR OLD.prior_accumulated_minor IS NOT NEW.prior_accumulated_minor
 OR OLD.created_at IS NOT NEW.created_at
BEGIN SELECT RAISE(ABORT,'Mapping dan histori awal aset immutable'); END;
