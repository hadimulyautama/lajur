//! Compiled source76 candidate only; live metadata/tenant validation and final ingress gates remain.
pub use super::combined76::{REGISTRY_SHA,PRESENT_SQL,REGISTRY_SQL};
pub const READ_SQL:&str="SELECT lajur.baca_kontrol_periode_buku($1::text,$2::jsonb)";
pub const APPLY_SQL:&str="SELECT lajur.simpan_kontrol_periode_buku($1::jsonb)";
