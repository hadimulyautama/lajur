//! Exact reviewed combined74 fixture contract; no environment pin override.
//! Beta assembly remains blocked until end-to-end and release gates pass.
pub const REGISTRY_SHA:Option<&str>=Some("71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206");
pub const PRESENT_SQL:&str="SELECT to_regprocedure('lajur.registri_inti_keuangan74()')IS NOT NULL";
pub const REGISTRY_SQL:&str="SELECT lajur.registri_inti_keuangan74()";
// Keep the existing dispatcher envelope. Materialize one invocation so even the
// writing branch cannot be evaluated twice while checking its result kind.
// A mismatched envelope becomes NULL: typed deserialization fails before COMMIT.
pub const READ_SQL:&str="WITH reply AS MATERIALIZED(SELECT lajur.permintaan_penjualan56('baca_retur_api74',jsonb_build_object('kind',$1::text,'query',$2::jsonb)) AS v) SELECT CASE WHEN v->>'kind'='object' THEN v->'data' END FROM reply";
pub const PREVIEW_SQL:&str="WITH reply AS MATERIALIZED(SELECT lajur.permintaan_penjualan56('pratinjau_retur_api74',jsonb_build_object('command',$1::jsonb)) AS v) SELECT CASE WHEN v->>'kind'='preview' THEN v->'data' END FROM reply";
pub const APPLY_SQL:&str="WITH reply AS MATERIALIZED(SELECT lajur.permintaan_penjualan56('simpan_retur_api74',jsonb_build_object('command',$1::jsonb)) AS v) SELECT CASE WHEN v->>'kind'='object' THEN v->'data' END FROM reply";
// Status carries the original intent for native payload comparison; it is a
// read-only operation, never a retry of simpan_retur_api74.
pub const STATUS_SQL:&str="WITH reply AS MATERIALIZED(SELECT lajur.permintaan_penjualan56('status_retur_api74',jsonb_build_object('command',$1::jsonb)) AS v) SELECT CASE WHEN v->>'kind'='object' THEN v->'data' END FROM reply";
