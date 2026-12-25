//! Read-only list of commercial purchase documents for one verified company.
use crate::business::{
    models::{
        Actor, Failure, Id,
        purchase_documents::{AssetDocument, AssetQuery, Document, Query, Snapshot},
        reads::Page,
    },
    ports::purchase_documents::PurchaseDocumentsRepository,
    services::input::Day,
};
use std::collections::BTreeSet;

fn inconsistent() -> Failure {
    Failure {
        code: "unavailable",
        field: String::new(),
        message: "Daftar Pembelian belum dapat dipastikan. Coba lagi.",
    }
}
fn search(q: &str, page: u32, per_page: u32) -> Result<(), Failure> {
    if q.chars().count() > 160 || q.chars().any(char::is_control) {
        return Err(Failure::invalid("q", "Pencarian maksimal 160 karakter."));
    }
    if !(1..=10_000).contains(&page) || ![10, 20, 50, 100].contains(&per_page) {
        return Err(Failure::invalid("page", "Halaman atau jumlah per halaman tidak sah."));
    }
    Ok(())
}
fn verify<'a, T: 'a>(
    actor: &Actor,
    (number, per_page): (u32, u32),
    snapshot: &'a Snapshot<T>,
    row: impl Fn(&'a T) -> (&'a Id, &'a str, &'a str, bool),
) -> Result<(), Failure> {
    if snapshot.company_id != actor.company {
        return Err(Failure::forbidden());
    }
    let page = &snapshot.documents;
    let info = &page.pagination;
    let shown = u64::from(number - 1) * u64::from(per_page) + page.items.len() as u64;
    if info.page != number
        || info.per_page != per_page
        || page.items.len() > per_page as usize
        || !page.items.is_empty() && (shown > info.total || info.more != (shown < info.total))
        || page.items.is_empty() && info.more
    {
        return Err(inconsistent());
    }
    let mut seen = BTreeSet::new();
    for item in &page.items {
        let (id, date, minor, matches) = row(item);
        Day::parse(date, "date").map_err(|_| inconsistent())?;
        let amount = minor.parse::<i64>().map_err(|_| inconsistent())?;
        if amount < 0 || amount.to_string() != minor || !matches || !seen.insert(id) {
            return Err(inconsistent());
        }
    }
    Ok(())
}
pub struct PurchaseDocuments<R>(pub R);
impl<R: PurchaseDocumentsRepository> PurchaseDocuments<R> {
    pub async fn list(&self, actor: &Actor, query: Query) -> Result<Page<Document>, Failure> {
        if actor.company != query.company || !actor.company_admin {
            return Err(Failure::forbidden());
        }
        search(&query.q, query.page, query.per_page)?;
        let snapshot = self.0.list(actor, &query).await?;
        verify(actor, (query.page, query.per_page), &snapshot, |row| {
            let matches = row.kind == query.kind.as_str() && query.status.accepts(&row.status);
            (&row.id, &row.date, &row.total_minor, matches)
        })?;
        Ok(snapshot.documents)
    }
    pub async fn assets(
        &self,
        actor: &Actor,
        query: AssetQuery,
    ) -> Result<Page<AssetDocument>, Failure> {
        if actor.company != query.company || !actor.company_admin {
            return Err(Failure::forbidden());
        }
        search(&query.q, query.page, query.per_page)?;
        let snapshot = self.0.assets(actor, &query).await?;
        verify(actor, (query.page, query.per_page), &snapshot, |row| {
            let matches = query.stage.holds(&row.kind) && query.status.accepts(&row.status);
            (&row.id, &row.date, &row.amount_minor, matches)
        })?;
        Ok(snapshot.documents)
    }
}

#[cfg(all(test, feature = "runtime"))]
mod tests {
    use super::*;
    use crate::business::{
        models::{
            purchase_documents::{AssetStage, Kind, StatusFilter},
            reads::{Choice, PageInfo},
        },
        ports::Operation,
    };
    use std::sync::atomic::{AtomicUsize, Ordering};

    fn id(n: u8) -> Id {
        Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"), "id").unwrap()
    }
    struct Fake(Snapshot, AtomicUsize);
    impl PurchaseDocumentsRepository for Fake {
        fn list<'a>(&'a self, _: &'a Actor, _: &'a Query) -> Operation<'a, Snapshot> {
            self.1.fetch_add(1, Ordering::SeqCst);
            Box::pin(async move { Ok(self.0.clone()) })
        }
        fn assets<'a>(
            &'a self,
            _: &'a Actor,
            _: &'a AssetQuery,
        ) -> Operation<'a, Snapshot<AssetDocument>> {
            self.1.fetch_add(1, Ordering::SeqCst);
            let row = &self.0.documents.items[0];
            let item = AssetDocument {
                id: row.id.clone(),
                kind: row.kind.clone(),
                number: row.number.clone(),
                date: row.date.clone(),
                supplier: row.supplier.clone(),
                amount_minor: row.total_minor.clone(),
                status: row.status.clone(),
            };
            let documents = Page { items: vec![item], pagination: self.0.documents.pagination.clone() };
            Box::pin(async move { Ok(Snapshot { company_id: self.0.company_id.clone(), documents }) })
        }
    }
    fn actor() -> Actor {
        Actor { id: id(1), company: id(2), company_admin: true }
    }
    fn query() -> Query {
        Query {
            company: id(2),
            kind: Kind::Quotation,
            q: String::new(),
            status: StatusFilter::parse("semua").unwrap(),
            page: 1,
            per_page: 10,
        }
    }
    fn case() -> PurchaseDocuments<Fake> {
        let row = Document {
            id: id(3),
            kind: "penawaran".into(),
            number: "PP-1".into(),
            revision: 1,
            date: "2026-12-25".into(),
            supplier: Choice { value: id(4).to_string(), label: "Pemasok".into() },
            total_minor: "60000".into(),
            tax_undetermined: false,
            status: "tercatat".into(),
        };
        let pagination = PageInfo { page: 1, per_page: 10, more: false, total: 1 };
        PurchaseDocuments(Fake(
            Snapshot { company_id: id(2), documents: Page { items: vec![row], pagination } },
            AtomicUsize::new(0),
        ))
    }
    #[tokio::test]
    async fn returns_the_verified_page() {
        let page = case().list(&actor(), query()).await.unwrap();
        assert_eq!((page.items.len(), page.pagination.total), (1, 1));
    }
    #[tokio::test]
    async fn invalid_scope_or_filter_never_reaches_persistence() {
        let case = case();
        let mut other = actor();
        other.company = id(9);
        assert_eq!(case.list(&other, query()).await.unwrap_err().code, "forbidden");
        let mut viewer = actor();
        viewer.company_admin = false;
        assert_eq!(case.list(&viewer, query()).await.unwrap_err().code, "forbidden");
        for change in [
            |q: &mut Query| q.per_page = 25,
            |q: &mut Query| q.page = 0,
            |q: &mut Query| q.page = 10_001,
            |q: &mut Query| q.q = "a".repeat(161),
            |q: &mut Query| q.q = "a\n".into(),
        ] {
            let mut q = query();
            change(&mut q);
            assert_eq!(case.list(&actor(), q).await.unwrap_err().code, "validation");
        }
        assert_eq!(case.0.1.load(Ordering::SeqCst), 0);
    }
    #[tokio::test]
    async fn foreign_or_inconsistent_rows_are_not_published() {
        let mut foreign = case();
        foreign.0.0.company_id = id(9);
        assert_eq!(foreign.list(&actor(), query()).await.unwrap_err().code, "forbidden");
        for change in [
            |s: &mut Snapshot| s.documents.items[0].kind = "pesanan".into(),
            |s: &mut Snapshot| s.documents.items[0].total_minor = "6e4".into(),
            |s: &mut Snapshot| s.documents.items[0].date = "2026-02-30".into(),
            |s: &mut Snapshot| s.documents.pagination.total = 0,
            |s: &mut Snapshot| s.documents.pagination.more = true,
            |s: &mut Snapshot| s.documents.pagination.page = 2,
        ] {
            let mut case = case();
            change(&mut case.0.0);
            assert_eq!(case.list(&actor(), query()).await.unwrap_err().code, "unavailable");
        }
        let mut q = query();
        q.status = StatusFilter::parse("disetujui").unwrap();
        assert_eq!(case().list(&actor(), q).await.unwrap_err().code, "unavailable");
    }
    fn assets(stage: &str, status: &str) -> AssetQuery {
        let stage = AssetStage::parse(stage).unwrap();
        let status = stage.filter(status).unwrap();
        AssetQuery { company: id(2), stage, q: String::new(), status, page: 1, per_page: 10 }
    }
    #[tokio::test]
    async fn an_asset_stage_accepts_only_its_own_documents() {
        assert!(case().assets(&actor(), assets("penawaran", "semua")).await.is_ok());
        for stage in ["pemesanan", "penerimaan", "tagihan"] {
            let error = case().assets(&actor(), assets(stage, "semua")).await.unwrap_err();
            assert_eq!(error.code, "unavailable", "{stage}");
        }
        for stage in ["penerimaan", "tagihan"] {
            for kind in ["pesanan", "pembelian"] {
                let mut case = case();
                case.0.0.documents.items[0].kind = kind.into();
                assert!(case.assets(&actor(), assets(stage, "semua")).await.is_ok());
            }
        }
        let filtered = case().assets(&actor(), assets("penawaran", "ditolak")).await;
        assert_eq!(filtered.unwrap_err().code, "unavailable");
    }
    #[tokio::test]
    async fn asset_scope_and_filters_stop_before_persistence() {
        let case = case();
        let mut viewer = actor();
        viewer.company_admin = false;
        let denied = case.assets(&viewer, assets("tagihan", "lunas")).await;
        assert_eq!(denied.unwrap_err().code, "forbidden");
        let mut query = assets("tagihan", "lunas");
        query.per_page = 25;
        assert_eq!(case.assets(&actor(), query).await.unwrap_err().code, "validation");
        assert_eq!(case.0.1.load(Ordering::SeqCst), 0);
        assert!(AssetStage::parse("retur").is_err());
        assert!(AssetStage::Order.filter("lunas").is_err());
    }
}
