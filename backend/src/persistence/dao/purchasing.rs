//! Settlement SQL dispatch on the same bounded, genuine-principal transport.
//! This is calibrated from the complete69 installer, never from an env override.
pub const REGISTRY_SHA: Option<&str> = Some("561aecae22950948c4fecb2d840cc86fe417f3c65c91e96e503c279ca40ca4a0");
pub const PRESENT_SQL: &str =
    "SELECT to_regprocedure('lajur.registri_penyelesaian69()')IS NOT NULL";
pub const REGISTRY_SQL: &str = "SELECT lajur.registri_penyelesaian69()";
pub const READ_SQL: &str = "SELECT lajur.baca_penyelesaian_pembelian69($1::text,$2::jsonb)";
pub const PREVIEW_SQL: &str = "SELECT lajur.pratinjau_penyelesaian_pembelian69($1::jsonb)";
pub const APPLY_SQL: &str = "SELECT lajur.simpan_penyelesaian_pembelian69($1::jsonb)";
