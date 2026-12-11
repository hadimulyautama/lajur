//! Additive read facade. Native fixture calibrated; formal migration number/integrator promotion pending.
pub const REGISTRY_SHA:Option<&str>=Some("dcf6aefc3771362790470239f8076054ea9f87e4d431eb906b56862c14e0604d");
pub const PRESENT_SQL:&str="SELECT to_regprocedure('lajur.registri_kesiapan_konversi()')IS NOT NULL";
pub const REGISTRY_SQL:&str="SELECT lajur.registri_kesiapan_konversi()";
pub const READ_SQL:&str="SELECT lajur.baca_kesiapan_konversi($1::text,$2::jsonb)";
