//! Tenant-scoped SELECT over the existing register and its journals; no schema change.
pub const READ_SQL: &str = include_str!("asset_register.sql");
#[cfg(test)]
mod tests {
    #[test]
    fn register_sql_only_reads_the_current_company() {
        let sql = super::READ_SQL.to_lowercase();
        for forbidden in ["insert ", "update ", "delete ", "set role", "for update", "%s"] {
            assert!(!sql.contains(forbidden), "{forbidden}");
        }
        assert!(sql.contains("lajur.konteks()") && sql.contains(".perusahaan_id = scope.perusahaan_id"));
        assert!(!crate::persistence::dao::receiving::Rpc::AssetRegisterRead.writing());
    }
}
