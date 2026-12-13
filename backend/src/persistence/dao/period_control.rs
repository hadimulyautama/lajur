//! Final combined successor/seal is deliberately unallocated. No env override or registry74 fallback.
pub const REGISTRY_SHA:Option<&str>=None;
pub const PRESENT_SQL:&str="SELECT false";
pub const REGISTRY_SQL:&str="SELECT NULL::text";
pub const READ_SQL:&str="SELECT lajur.baca_kontrol_periode_buku($1::text,$2::jsonb)";
pub const APPLY_SQL:&str="SELECT lajur.simpan_kontrol_periode_buku($1::jsonb)";
