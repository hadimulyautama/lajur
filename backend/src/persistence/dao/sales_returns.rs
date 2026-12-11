//! Unsealed until the full74 composition, DTO façade and independent pins pass.
//! None is deliberate: no env override can enable a partial financial writer.
pub const REGISTRY_SHA:Option<&str>=None;
pub const PRESENT_SQL:&str="SELECT to_regprocedure('lajur.registri_retur_penjualan74()')IS NOT NULL";
pub const REGISTRY_SQL:&str="SELECT lajur.registri_retur_penjualan74()";
// Keep the existing dispatcher envelope. Materialize one invocation so even the
// writing branch cannot be evaluated twice while checking its result kind.
// A mismatched envelope becomes NULL: typed deserialization fails before COMMIT.
pub const READ_SQL:&str="WITH reply AS MATERIALIZED(SELECT lajur.permintaan_penjualan56('baca_retur_api74',jsonb_build_object('kind',$1::text,'query',$2::jsonb)) AS v) SELECT CASE WHEN v->>'kind'='object' THEN v->'data' END FROM reply";
pub const PREVIEW_SQL:&str="WITH reply AS MATERIALIZED(SELECT lajur.permintaan_penjualan56('pratinjau_retur_api74',jsonb_build_object('command',$1::jsonb)) AS v) SELECT CASE WHEN v->>'kind'='preview' THEN v->'data' END FROM reply";
pub const APPLY_SQL:&str="WITH reply AS MATERIALIZED(SELECT lajur.permintaan_penjualan56('simpan_retur_api74',jsonb_build_object('command',$1::jsonb)) AS v) SELECT CASE WHEN v->>'kind'='object' THEN v->'data' END FROM reply";
// Status carries the original intent for native payload comparison; it is a
// read-only operation, never a retry of simpan_retur_api74.
pub const STATUS_SQL:&str="WITH reply AS MATERIALIZED(SELECT lajur.permintaan_penjualan56('status_retur_api74',jsonb_build_object('command',$1::jsonb)) AS v) SELECT CASE WHEN v->>'kind'='object' THEN v->'data' END FROM reply";
