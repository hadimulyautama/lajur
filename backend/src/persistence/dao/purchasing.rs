//! Settlement SQL dispatch on the same bounded, genuine-principal transport.
//! This is calibrated from the complete69 installer, never from an env override.
pub const REGISTRY_SHA: Option<&str> = Some("de71c6008c7a9871942a7b24d936aae60c2bdc2a12b24a891c828e8b2a8f59aa");
pub const PRESENT_SQL: &str =
    "SELECT to_regprocedure('lajur.registri_penyelesaian69()')IS NOT NULL";
pub const REGISTRY_SQL: &str = "SELECT lajur.registri_penyelesaian69()";
pub const READ_SQL: &str = "SELECT lajur.baca_penyelesaian_pembelian69($1::text,$2::jsonb)";
/// The same reader, with the document each return or refund came from.
pub const DOCUMENTS_SQL: &str = "SELECT lajur.baca_dokumen_pembelian79($2::jsonb)WHERE $1::text='documents'";
pub const PREVIEW_SQL: &str = "SELECT lajur.pratinjau_penyelesaian_pembelian69($1::jsonb)";
pub const APPLY_SQL: &str = "SELECT lajur.simpan_penyelesaian_pembelian69($1::jsonb)";
