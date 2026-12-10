//! Exact native71 source registry; release still needs complete package QA.
pub const REGISTRY_SHA:Option<&str>=Some("e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6");
pub const PRESENT_SQL:&str="SELECT to_regprocedure('lajur.registri_uang_pemasok71()')IS NOT NULL";
pub const REGISTRY_SQL:&str="SELECT lajur.registri_uang_pemasok71()";
pub const READ_SQL:&str="SELECT lajur.baca_uang_pemasok71($1::text,$2::jsonb)";
pub const PREVIEW_SQL:&str="SELECT lajur.pratinjau_uang_pemasok71($1::jsonb)";
pub const APPLY_SQL:&str="SELECT lajur.simpan_uang_pemasok71($1::jsonb)";
pub const CANCEL_SQL:&str="SELECT lajur.batalkan_permintaan_uang_pemasok71($1::jsonb)";
