//! Read-only list of commercial purchase documents for one verified company.
use crate::business::{
    models::{
        Actor, Failure, Id,
        purchase_documents::{AssetDocument, AssetQuery, Document, Payments, Query},
        reads::Page,
    },
    ports::purchase_documents::PurchaseDocumentsRepository,
    services::listing::{amount, day, search, verify},
};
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
            (&row.id, matches && day(&row.date) && amount(&row.total_minor))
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
            (&row.id, matches && day(&row.date) && amount(&row.amount_minor))
        })?;
        Ok(snapshot.documents)
    }
    pub async fn payments(&self, actor: &Actor, company: &Id, id: Id) -> Result<Payments, Failure> {
        if actor.company != *company || !actor.company_admin {
            return Err(Failure::forbidden());
        }
        let snapshot = self.0.payments(actor, &id).await?;
        if snapshot.company_id != actor.company {
            return Err(Failure::forbidden());
        }
        if !balanced(&id, &snapshot.payments) {
            return Err(Failure {
                code: "unavailable",
                field: String::new(),
                message: "Ringkasan pembayaran belum dapat diverifikasi. Coba lagi.",
            });
        }
        Ok(snapshot.payments)
    }
}
/// An advance is allocated, returned or still held; no more than the invoice is owed.
fn balanced(id: &Id, value: &Payments) -> bool {
    let number = |raw: &str| amount(raw).then(|| raw.parse::<i128>().ok()).flatten();
    let sum = |parts: [&str; 3]| parts.into_iter().map(number).sum::<Option<i128>>();
    value.id == *id
        && ["goods_order", "asset_purchase"].contains(&value.scope.as_str())
        && number(&value.advance_minor).is_some()
        && number(&value.advance_minor)
            == sum([&value.allocated_minor, &value.refunded_minor, &value.advance_remaining_minor])
        && number(&value.paid_minor).is_some()
        && number(&value.payable_minor).is_some()
        && number(&value.payable_minor) <= number(&value.gross_minor)
}

#[cfg(all(test, feature = "runtime"))]
mod tests {
    use super::*;
    use crate::business::{
        models::{
            Id,
            purchase_documents::{AssetStage, Kind, PaymentSnapshot, Snapshot},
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
        fn payments<'a>(&'a self, _: &'a Actor, _: &'a Id) -> Operation<'a, PaymentSnapshot> {
            self.1.fetch_add(1, Ordering::SeqCst);
            let row = &self.0.documents.items[0];
            let payments = Payments {
                id: row.id.clone(),
                scope: "goods_order".into(),
                kind: "pesanan".into(),
                number: row.number.clone(),
                status: "disetujui".into(),
                supplier: row.supplier.clone(),
                advance_minor: "30000".into(),
                allocated_minor: "20000".into(),
                refunded_minor: "4000".into(),
                advance_remaining_minor: "6000".into(),
                invoiced: true,
                gross_minor: row.total_minor.clone(),
                paid_minor: "15000".into(),
                payable_minor: "25000".into(),
            };
            Box::pin(async move { Ok(PaymentSnapshot { company_id: self.0.company_id.clone(), payments }) })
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
            status: Kind::Order.filter("semua").unwrap(),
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
        let pagination = PageInfo { page: 1, per_page: 10, more: false, total: Some(1) };
        PurchaseDocuments(Fake(
            Snapshot { company_id: id(2), documents: Page { items: vec![row], pagination } },
            AtomicUsize::new(0),
        ))
    }
    #[tokio::test]
    async fn returns_the_verified_page() {
        let page = case().list(&actor(), query()).await.unwrap();
        assert_eq!((page.items.len(), page.pagination.total), (1, Some(1)));
    }
    #[test]
    fn waiting_for_goods_covers_two_order_states_only() {
        let waiting = Kind::Order.filter("perlu_diterima").unwrap();
        assert!(waiting.accepts("belum_diterima") && waiting.accepts("diterima_sebagian"));
        assert!(!waiting.accepts("selesai") && !waiting.accepts("dibatalkan"));
        assert!(Kind::Quotation.filter("perlu_diterima").is_err());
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
            |s: &mut Snapshot| s.documents.pagination.total = Some(0),
            |s: &mut Snapshot| s.documents.pagination.more = true,
            |s: &mut Snapshot| s.documents.pagination.page = 2,
        ] {
            let mut case = case();
            change(&mut case.0.0);
            assert_eq!(case.list(&actor(), query()).await.unwrap_err().code, "unavailable");
        }
        let mut q = query();
        q.status = Kind::Order.filter("selesai").unwrap();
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
    #[tokio::test]
    async fn payments_are_published_only_when_they_add_up() {
        let read = |case: PurchaseDocuments<Fake>, by: Actor, wanted: u8| async move {
            case.payments(&by, &id(2), id(wanted)).await.map_err(|error| error.code)
        };
        assert_eq!(read(case(), actor(), 3).await.unwrap().advance_remaining_minor, "6000");
        assert_eq!(read(case(), actor(), 8).await.unwrap_err(), "unavailable");
        let mut unbalanced = case();
        unbalanced.0.0.documents.items[0].total_minor = "24999".into();
        assert_eq!(read(unbalanced, actor(), 3).await.unwrap_err(), "unavailable");
        let mut foreign = case();
        foreign.0.0.company_id = id(9);
        assert_eq!(read(foreign, actor(), 3).await.unwrap_err(), "forbidden");
        let mut viewer = actor();
        viewer.company_admin = false;
        assert_eq!(read(case(), viewer, 3).await.unwrap_err(), "forbidden");
    }
}
