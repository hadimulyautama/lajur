//! Tenant-scoped SELECTs over the journal; no schema change.
//! Optional modules are joined only when this principal can read them, so a
//! company without them still sees its movements.
const ACCOUNTS_SQL: &str = include_str!("cash_accounts.sql");
const MOVEMENTS_SQL: &str = include_str!("cash_movements.sql");

/// A journal family that can reverse an earlier one: tables, FROM clause,
/// reversed journal and the journal that reverses it.
type Family = (&'static [&'static str], &'static str, &'static str, &'static str);
const REMOVED: &str = "jurnal_biaya_dihapus";
const EVIDENCE: [&str; 2] = ["kas_bank_alokasi", "kas_bank_peristiwa"];
const FAMILIES: &[Family] = &[
    (&["nomor_jurnal37"], "lajur.nomor_jurnal37 c", "c.asal_jurnal", "c.jurnal_id"),
    (&["jurnal_manual"], "lajur.jurnal_manual c JOIN lajur.jurnal_manual p ON (p.perusahaan_id, p.id) = (c.perusahaan_id, c.asal_id)", "p.jurnal_id", "c.pembalik_id"),
    (&["koreksi_dokumen_biaya", "posting_dokumen_biaya"], "lajur.koreksi_dokumen_biaya c JOIN lajur.posting_dokumen_biaya p ON (p.perusahaan_id, p.id) = (c.perusahaan_id, c.asal_id)", "p.jurnal_id", "c.jurnal_pembalik"),
    (&["koreksi_pembayaran_item"], "lajur.koreksi_pembayaran_item c", "c.pembayaran_id", "c.jurnal_id"),
    (&["jurnal_penghapusan_biaya"], "lajur.jurnal_penghapusan_biaya c", "c.asal_id", "c.jurnal_id"),
    (&["koreksi_penerimaan_jasa"], "lajur.koreksi_penerimaan_jasa c", "c.asal_id", "c.pembalik_id"),
    (&["pembayaran_pembelian"], "lajur.pembayaran_pembelian c JOIN lajur.pembayaran_pembelian p ON (p.perusahaan_id, p.id) = (c.perusahaan_id, c.asal_id)", "p.jurnal_id", "c.jurnal_id"),
    (&["kaki_jurnal_penjualan47"], "lajur.kaki_jurnal_penjualan47 c", "c.asal_jurnal_id", "c.jurnal_id"),
    (&["versi_dp_pemesanan45"], "lajur.versi_dp_pemesanan45 c JOIN lajur.versi_dp_pemesanan45 p ON (p.perusahaan_id, p.id) = (c.perusahaan_id, c.asal_id)", "p.jurnal_id", "c.pembalik_id"),
    (&["biaya_dimuka"], "lajur.biaya_dimuka c JOIN lajur.biaya_dimuka p ON (p.perusahaan_id, p.id) = (c.perusahaan_id, c.asal_id)", "p.jurnal_bayar", "c.pembalik_id"),
];
/// Names of the optional tables above that this principal may read.
pub const READABLE_SQL: &str = "SELECT coalesce(array_agg(n), '{}') FROM unnest($1::text[]) t(n) \
    WHERE CASE WHEN to_regclass('lajur.' || n) IS NULL THEN false ELSE has_table_privilege('lajur.' || n, 'SELECT') END";
pub fn optional() -> Vec<String> {
    let families = FAMILIES.iter().flat_map(|family| family.0.iter().copied());
    families.chain(EVIDENCE).chain([REMOVED]).map(str::to_owned).collect()
}
/// Built from the constants in this file only; a request never adds SQL text.
pub fn sql(kind: &str, readable: &[String]) -> Option<String> {
    let has = |names: &[&str]| names.iter().all(|name| readable.iter().any(|value| value == name));
    match kind {
        "accounts" => return Some(ACCOUNTS_SQL.to_owned()),
        "movements" => {}
        _ => return None,
    }
    let visible = if has(&[REMOVED]) {
        "AND NOT EXISTS (SELECT FROM lajur.jurnal_biaya_dihapus h WHERE (h.perusahaan_id, h.jurnal_id) = (j.perusahaan_id, j.id))"
    } else {
        ""
    };
    let evidence = if has(&EVIDENCE) {
        "SELECT s.id AS jurnal_id, s.urutan, count(x.cocok_id) > 0 AS terbukti,
         coalesce(sum(x.jumlah_minor) FILTER (WHERE NOT EXISTS (SELECT FROM lajur.kas_bank_peristiwa e
           WHERE (e.perusahaan_id, e.cocok_id, e.aksi) = (x.perusahaan_id, x.cocok_id, 'batal'))), 0) AS terpakai
         FROM scope CROSS JOIN selected s
         LEFT JOIN lajur.kas_bank_alokasi x ON (x.perusahaan_id, x.jurnal_id, x.urutan) = (scope.perusahaan_id, s.id, s.urutan)
         GROUP BY s.id, s.urutan"
    } else {
        "SELECT NULL::uuid AS jurnal_id, NULL::integer AS urutan, false AS terbukti, NULL::numeric AS terpakai WHERE false"
    };
    let families: Vec<String> = FAMILIES
        .iter()
        .filter(|family| has(family.0))
        .map(|(_, from, original, reversal)| {
            format!("SELECT {original} AS asal FROM {from} WHERE c.perusahaan_id = (SELECT perusahaan_id FROM scope) AND {reversal} IS NOT NULL AND {original} IN (SELECT id FROM selected)")
        })
        .collect();
    let reversed = if families.is_empty() {
        "SELECT NULL::uuid AS asal WHERE false".to_owned()
    } else {
        families.join(" UNION ")
    };
    Some(
        MOVEMENTS_SQL
            .replace("/*visible*/", visible)
            .replace("/*evidence*/", evidence)
            .replace("/*reversed*/", &reversed),
    )
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn cash_sql_only_reads_the_current_company() {
        for (kind, readable) in [("accounts", vec![]), ("movements", vec![]), ("movements", optional())] {
            let sql = sql(kind, &readable).unwrap().to_lowercase();
            for forbidden in ["insert ", "update ", "delete ", "set role", "for update", "/*"] {
                assert!(!sql.contains(forbidden), "{kind} {forbidden}");
            }
            assert!(sql.contains("lajur.konteks()") && sql.contains(".perusahaan_id = scope.perusahaan_id"));
            assert_eq!(sql.contains("kas_bank_peristiwa"), !readable.is_empty());
        }
        assert!(sql("lain", &[]).is_none());
        assert!(!crate::persistence::dao::receiving::Rpc::CashBankRead.writing());
    }
}
