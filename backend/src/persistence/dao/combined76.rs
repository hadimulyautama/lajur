//! Compiled source76 candidate; per-request live metadata/tenant checks remain mandatory.
//! Does not activate a feature, migrate a database, or waive the release gates.
pub const REGISTRY_SHA:Option<&str>=Some("c292fa0ece2dc0d593ad3df25fba728e57874787b2736984e554094a9fa2ae2a");
pub const PRESENT_SQL:&str="SELECT to_regclass('lajur.peristiwa_periode_buku')IS NOT NULL OR to_regclass('lajur.revisi_penyesuaian_aset_kandidat')IS NOT NULL OR to_regprocedure('lajur._kontrak_shared_penyesuaian_aset()')IS NOT NULL OR to_regprocedure('lajur._cash_supplier71_projection(uuid,jsonb)')IS NOT NULL";
pub const REGISTRY_SQL:&str=include_str!("combined76_registry.sql");
