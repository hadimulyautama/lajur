//! Reviewed final native72 registry (compatible through73/74); absent reviewed seal deliberately blocks all calls.
pub const REGISTRY_SHA: Option<&str> = Some("12cb15cffbc9618109742d7a35491b84011f7e48bbb08a735bb84839a73aa0fc");
pub const PRESENT_SQL: &str = "SELECT to_regprocedure('lajur.registri_lot_fisik72()')IS NOT NULL";
pub const REGISTRY_SQL: &str = "SELECT lajur.registri_lot_fisik72()";
pub const READ_SQL: &str = "SELECT lajur.baca_konversi_lot72($1::text,$2::jsonb)";
pub const PREVIEW_SQL: &str = "SELECT lajur.pratinjau_konversi_lot72($1::jsonb)";
pub const APPLY_SQL: &str = "SELECT lajur.simpan_konversi_lot72($1::jsonb)";
pub const CANCEL_SQL: &str = "SELECT lajur.batalkan_permintaan_konversi_lot72($1::jsonb)";
