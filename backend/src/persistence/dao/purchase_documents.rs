//! Tenant-scoped SELECT over the existing document tables; no schema change.
//! The installed settlement package seal also proves its document prerequisite.
pub const READ_SQL: &str = include_str!("purchase_documents.sql");
#[cfg(test)]
mod tests {
    #[test]
    fn purchase_documents_sql_only_reads_the_current_company() {
        let sql = super::READ_SQL.to_lowercase();
        for forbidden in ["insert ", "update ", "delete ", "set role", "for update"] {
            assert!(!sql.contains(forbidden), "{forbidden}");
        }
        assert!(sql.contains("d.perusahaan_id = scope.perusahaan_id"));
        assert!(sql.contains("lajur.konteks()"));
        assert!(!crate::persistence::dao::receiving::Rpc::PurchaseDocumentsRead.writing());
    }
}
