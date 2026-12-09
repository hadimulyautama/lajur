//! Exact70 registry is calibrated only after complete native install/restore.
//! Until then the API remains fail-closed; no environment override is accepted.
pub const REGISTRY_SHA:Option<&str>=None;
pub const PRESENT_SQL:&str="SELECT to_regprocedure('lajur.registri_uang_muka70()')IS NOT NULL";
pub const REGISTRY_SQL:&str="SELECT lajur.registri_uang_muka70()";
pub const READ_SQL:&str="SELECT lajur.baca_uang_muka_pembelian70($1::text,$2::jsonb)";
pub const PREVIEW_SQL:&str="SELECT lajur.pratinjau_uang_muka_pembelian70($1::jsonb)";
pub const APPLY_SQL:&str="SELECT lajur.simpan_uang_muka_pembelian70($1::jsonb)";

pub const CANCEL_SQL:&str="SELECT lajur.batalkan_permintaan_uang_muka70($1::jsonb)";
