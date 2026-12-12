//! Uses existing schema74 SELECT rights and the shared genuine-principal RR/RO DAO.
pub const REGISTRY_SHA: Option<&str> = Some("71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206");
pub const PRESENT_SQL: &str = "SELECT to_regprocedure('lajur.registri_inti_keuangan74()')IS NOT NULL";
pub const REGISTRY_SQL: &str = "SELECT lajur.registri_inti_keuangan74()";
pub const SNAPSHOT_SQL: &str = include_str!("closing_preview.sql");
#[cfg(test)]mod tests{
 #[test]fn closing_preview_sql_has_no_worker_queue_or_heartbeat_source(){let q=super::SNAPSHOT_SQL.to_lowercase();for forbidden in["jatuh_tempo41(","jatuh_tempo58(","jatuh_tempo62(","kesehatan_","insert into","update lajur","delete from","set role"]{assert!(!q.contains(forbidden),"{forbidden}")}}
 #[test]fn closing_preview_uses_existing74_registry_only(){assert_eq!(super::REGISTRY_SHA,crate::persistence::dao::sales_returns::REGISTRY_SHA);assert!(super::SNAPSHOT_SQL.contains("'nol'"));assert!(super::SNAPSHOT_SQL.contains("ok.amount=0 AND ok.journal_id IS NULL"));}
}
