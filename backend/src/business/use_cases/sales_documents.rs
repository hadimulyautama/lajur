//! Read-only sales lists for one verified company.
use crate::business::{
    models::{
        Actor, Failure,
        reads::Page,
        sales_documents::{SalesDocument, SalesFilter, SalesQuery},
    },
    ports::sales_documents::SalesDocumentsRepository,
    services::listing::{amount, day, search, verify_uncounted},
};

/// A row must belong to the list that was asked for and carry its own figures.
fn belongs(filter: SalesFilter, row: &SalesDocument) -> bool {
    let credit = row.credit_minor.as_deref().is_some_and(|value| value != "0");
    let status = match filter.status {
        None => row.status != "dihapus" && filter.stage.knows(&row.status),
        // An invoice can still be owed while the customer also holds credit.
        Some("kredit_pelanggan") => credit,
        Some(wanted) => row.status == wanted,
    };
    let invoice = filter.stage.as_str() == "barang";
    let delivery = filter.stage.as_str() == "pengiriman";
    status
        && day(&row.date)
        && row.due_date.as_deref().is_none_or(day)
        && [&row.total_minor, &row.remaining_minor, &row.credit_minor]
            .into_iter()
            .flatten()
            .all(|value| amount(value))
        && row.total_minor.is_some() != delivery
        && row.delivery.is_some() == delivery
        && row.remaining_minor.is_some() == invoice
        && row.credit_minor.is_some() == invoice
}
pub struct SalesDocuments<R>(pub R);
impl<R: SalesDocumentsRepository> SalesDocuments<R> {
    pub async fn list(&self, actor: &Actor, query: SalesQuery) -> Result<Page<SalesDocument>, Failure> {
        if actor.company != query.company || !actor.company_admin {
            return Err(Failure::forbidden());
        }
        search(&query.q, query.page, query.per_page)?;
        let snapshot = self.0.list(actor, &query).await?;
        verify_uncounted(actor, (query.page, query.per_page), &snapshot, |row| {
            (&row.id, belongs(query.filter, row))
        })?;
        Ok(snapshot.documents)
    }
}

#[cfg(all(test, feature = "runtime"))]
mod tests {
    use super::*;
    use crate::business::{
        models::{
            Id,
            reads::{PageInfo, Snapshot},
            sales_documents::Delivery,
        },
        ports::Operation,
    };
    use std::sync::atomic::{AtomicUsize, Ordering};

    fn id(n: u8) -> Id {
        Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"), "id").unwrap()
    }
    struct Fake(SalesDocument, Id, Option<u64>, AtomicUsize);
    impl SalesDocumentsRepository for Fake {
        fn list<'a>(&'a self, _: &'a Actor, _: &'a SalesQuery) -> Operation<'a, Snapshot<SalesDocument>> {
            self.3.fetch_add(1, Ordering::SeqCst);
            let pagination = PageInfo { page: 1, per_page: 10, more: false, total: self.2 };
            let documents = Page { items: vec![self.0.clone()], pagination };
            Box::pin(async move { Ok(Snapshot { company_id: self.1.clone(), documents }) })
        }
    }
    fn actor() -> Actor {
        Actor { id: id(1), company: id(2), company_admin: true }
    }
    fn row(status: &str) -> SalesDocument {
        SalesDocument {
            id: id(3),
            number: "PJ-1".into(),
            date: "2026-12-25".into(),
            due_date: None,
            customer: "Contoh".into(),
            status: status.into(),
            total_minor: Some("60000".into()),
            remaining_minor: None,
            credit_minor: None,
            delivery: None,
        }
    }
    fn invoice(status: &str, credit: &str) -> SalesDocument {
        let mut value = row(status);
        (value.remaining_minor, value.credit_minor) = (Some("100".into()), Some(credit.into()));
        value
    }
    fn case(row: SalesDocument) -> SalesDocuments<Fake> {
        SalesDocuments(Fake(row, id(2), Some(1), AtomicUsize::new(0)))
    }
    fn query(stage: &str, status: &str) -> SalesQuery {
        let filter = SalesFilter::parse(stage, status).unwrap();
        SalesQuery { company: id(2), filter, q: String::new(), page: 1, per_page: 10 }
    }
    #[tokio::test]
    async fn rows_outside_the_requested_list_are_refused() {
        let mut delivery = row("tercatat");
        delivery.total_minor = None;
        delivery.delivery = Some(Delivery {
            order_number: "SO-1".into(),
            item: "Beras".into(),
            quantity: "2.5".into(),
            unit: "kg".into(),
        });
        for (stage, status, row) in [
            ("penawaran", "semua", row("draf")),
            ("penawaran", "dihapus", row("dihapus")),
            ("pengiriman", "semua", delivery.clone()),
            ("barang", "semua", invoice("lunas", "0")),
            ("barang", "kredit_pelanggan", invoice("sebagian", "5")),
        ] {
            assert!(case(row).list(&actor(), query(stage, status)).await.is_ok(), "{stage} {status}");
        }
        for (stage, status, row) in [
            ("penawaran", "semua", row("dihapus")),
            ("penawaran", "terkirim", row("draf")),
            ("pemesanan", "semua", row("draf")),
            ("penawaran", "semua", invoice("draf", "0")),
            ("penawaran", "semua", delivery),
            ("barang", "semua", row("lunas")),
            ("barang", "kredit_pelanggan", invoice("lunas", "0")),
        ] {
            let error = case(row).list(&actor(), query(stage, status)).await.unwrap_err();
            assert_eq!(error.code, "unavailable", "{stage} {status}");
        }
    }
    #[tokio::test]
    async fn access_is_checked_and_a_missing_total_is_not_an_error() {
        let mut uncounted = case(invoice("lunas", "0"));
        uncounted.0.2 = None;
        assert!(uncounted.list(&actor(), query("barang", "lunas")).await.is_ok());
        let mut other = case(row("draf"));
        other.0.1 = id(9);
        assert_eq!(other.list(&actor(), query("jasa", "draf")).await.unwrap_err().code, "forbidden");
        let case = case(row("draf"));
        let mut viewer = actor();
        viewer.company_admin = false;
        assert_eq!(case.list(&viewer, query("jasa", "draf")).await.unwrap_err().code, "forbidden");
        let mut wide = query("jasa", "draf");
        wide.per_page = 25;
        assert_eq!(case.list(&actor(), wide).await.unwrap_err().code, "validation");
        assert_eq!(case.0.3.load(Ordering::SeqCst), 0);
    }
}
