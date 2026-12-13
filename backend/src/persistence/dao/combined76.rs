//! Compiled source76 candidate; per-request live metadata/tenant checks remain mandatory.
//! Does not activate a feature, migrate a database, or waive the release gates.
pub const REGISTRY_SHA:Option<&str>=Some("7819e3f47cb87bbea4f5ff5c17376f0b49ab243682d81d961afc5becedaf1a4a");
pub const PRESENT_SQL:&str="SELECT to_regclass('lajur.peristiwa_periode_buku')IS NOT NULL OR to_regclass('lajur.revisi_penyesuaian_aset_kandidat')IS NOT NULL OR to_regprocedure('lajur._kontrak_shared_penyesuaian_aset()')IS NOT NULL OR to_regprocedure('lajur._cash_supplier71_projection(uuid,jsonb)')IS NOT NULL";
pub const REGISTRY_SQL:&str=include_str!("combined76_registry.sql");
