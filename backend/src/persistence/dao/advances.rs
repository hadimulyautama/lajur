//! Exact70 registry calibrated by native fresh install/source-target restore.
//! No environment override or marker-only fallback is accepted.
pub const REGISTRY_SHA:Option<&str>=Some("fd5d77f539d91c4332cac55b8afa99039f46ef57333808d2b4040e29587700e0");
pub const PRESENT_SQL:&str="SELECT to_regprocedure('lajur.registri_uang_muka70()')IS NOT NULL";
pub const REGISTRY_SQL:&str="SELECT lajur.registri_uang_muka70()";
pub const READ_SQL:&str="SELECT lajur.baca_uang_muka_pembelian70($1::text,$2::jsonb)";
pub const PREVIEW_SQL:&str="SELECT lajur.pratinjau_uang_muka_pembelian70($1::jsonb)";
pub const APPLY_SQL:&str="SELECT lajur.simpan_uang_muka_pembelian70($1::jsonb)";

pub const CANCEL_SQL:&str="SELECT lajur.batalkan_permintaan_uang_muka70($1::jsonb)";
