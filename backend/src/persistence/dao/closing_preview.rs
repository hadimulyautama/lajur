//! Monthly read uses the same canonical period kernel, metadata and RR/RO DAO.
//! Keep the old query file immutable as a historical source-builder recipe.
pub use super::combined76::{REGISTRY_SHA,PRESENT_SQL,REGISTRY_SQL};
pub const SNAPSHOT_SQL:&str="SELECT lajur.baca_kontrol_periode_buku('month_preview',$1::jsonb)";
#[cfg(test)]mod tests{
 #[test]fn closing_preview_sql_has_no_worker_queue_or_heartbeat_source(){let q=include_str!("closing_preview.sql").to_lowercase();for forbidden in["jatuh_tempo41(","jatuh_tempo58(","jatuh_tempo62(","kesehatan_","insert into","update lajur","delete from","set role"]{assert!(!q.contains(forbidden),"{forbidden}")}}
 #[test]fn monthly_bridge_contract_uses_same_allocated_seal_and_only_public_read_facade(){assert_eq!(super::REGISTRY_SHA,super::super::period_control::REGISTRY_SHA);assert_eq!(super::REGISTRY_SHA,Some("7819e3f47cb87bbea4f5ff5c17376f0b49ab243682d81d961afc5becedaf1a4a"));assert_eq!(super::SNAPSHOT_SQL,"SELECT lajur.baca_kontrol_periode_buku('month_preview',$1::jsonb)");/* Unchanged RPC writing predicate stays private and its existing receiving-module proof is reused. */}
}
