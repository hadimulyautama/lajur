//! Tenant-scoped SELECTs over the existing sales tables; no schema change.
const DOCUMENTS_SQL: &str = include_str!("sales_documents.sql");
const INVOICES_SQL: &str = include_str!("sales_invoices.sql");
pub fn sql(stage: &str) -> Option<&'static str> {
    match stage {
        "penawaran" | "pemesanan" | "pengiriman" | "jasa" => Some(DOCUMENTS_SQL),
        "barang" => Some(INVOICES_SQL),
        _ => None,
    }
}
#[cfg(test)]
mod tests {
    #[test]
    fn sales_sql_only_reads_the_current_company() {
        for stage in ["penawaran", "barang"] {
            let sql = super::sql(stage).unwrap().to_lowercase();
            for forbidden in ["insert ", "update ", "delete ", "set role", "for update"] {
                assert!(!sql.contains(forbidden), "{stage} {forbidden}");
            }
            assert!(sql.contains("lajur.konteks()"), "{stage}");
            assert!(sql.contains(".perusahaan_id = scope.perusahaan_id"), "{stage}");
        }
        assert!(super::sql("retur").is_none());
        assert!(!crate::persistence::dao::receiving::Rpc::SalesDocumentsRead.writing());
    }
}
