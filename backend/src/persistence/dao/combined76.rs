//! Compiled source76 candidate; per-request live metadata/tenant checks remain mandatory.
//! Does not activate a feature, migrate a database, or waive the release gates.
pub const REGISTRY_SHA:Option<&str>=Some("8e077083efa03e74d5f716e36a67eb9fdbfa197725ca703acb848b13ef62a0e5");
pub const PRESENT_SQL:&str="SELECT to_regclass('lajur.peristiwa_periode_buku')IS NOT NULL OR to_regclass('lajur.revisi_penyesuaian_aset_kandidat')IS NOT NULL OR to_regprocedure('lajur._kontrak_shared_penyesuaian_aset()')IS NOT NULL OR to_regprocedure('lajur._cash_supplier71_projection(uuid,jsonb)')IS NOT NULL";
pub const REGISTRY_SQL:&str=include_str!("combined76_registry.sql");
