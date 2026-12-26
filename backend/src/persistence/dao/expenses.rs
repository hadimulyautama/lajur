//! Tenant-scoped SELECTs over the existing expense tables; no schema change.
//! The installed settlement package seal also proves its expense prerequisites.
const DOCUMENTS_SQL: &str = include_str!("expense_documents.sql");
const SCHEDULES_SQL: &str = include_str!("expense_schedules.sql");
const PREPAID_SQL: &str = include_str!("expense_prepaid.sql");
const PAYEES_SQL: &str = include_str!("expense_payees.sql");
pub fn sql(kind: &str) -> Option<&'static str> {
    match kind {
        "documents" => Some(DOCUMENTS_SQL),
        "schedules" => Some(SCHEDULES_SQL),
        "prepaid" => Some(PREPAID_SQL),
        "payees" => Some(PAYEES_SQL),
        _ => None,
    }
}
#[cfg(test)]
mod tests {
    #[test]
    fn expense_sql_only_reads_the_current_company() {
        for kind in ["documents", "schedules", "prepaid", "payees"] {
            let sql = super::sql(kind).unwrap().to_lowercase();
            for forbidden in ["insert ", "update ", "delete ", "set role", "for update"] {
                assert!(!sql.contains(forbidden), "{kind} {forbidden}");
            }
            assert!(sql.contains("lajur.konteks()"), "{kind}");
            assert!(sql.contains(".perusahaan_id = scope.perusahaan_id"), "{kind}");
        }
        assert!(super::sql("lain").is_none());
        assert!(!crate::persistence::dao::receiving::Rpc::ExpensesRead.writing());
    }
}
