//! Unsealed until the full74 composition, DTO façade and independent pins pass.
//! None is deliberate: no env override can enable a partial financial writer.
pub const REGISTRY_SHA:Option<&str>=None;
pub const PRESENT_SQL:&str="SELECT to_regprocedure('lajur.registri_retur_penjualan74()')IS NOT NULL";
pub const REGISTRY_SQL:&str="SELECT lajur.registri_retur_penjualan74()";
pub const READ_SQL:&str="SELECT lajur.permintaan_penjualan56('baca_retur_api74',jsonb_build_object('kind',$1::text,'query',$2::jsonb))";
pub const PREVIEW_SQL:&str="SELECT lajur.permintaan_penjualan56('pratinjau_retur_api74',$1::jsonb)";
pub const APPLY_SQL:&str="SELECT lajur.permintaan_penjualan56('simpan_retur_api74',$1::jsonb)";
