//! Read-only cash and bank lists for one verified company.
use crate::business::{
    models::{
        Actor, Failure,
        cash_bank::{CashAccount, CashMovement, CashQuery},
        reads::Page,
    },
    ports::cash_bank::CashBankRepository,
    services::listing::{amount, day, search, verify},
};

const STATUSES: [&str; 5] = ["belum_diverifikasi", "belum_cocok", "sebagian", "cocok", "perlu_tinjau"];
fn allowed(actor: &Actor, query: &CashQuery) -> Result<(), Failure> {
    if actor.company != query.company || !actor.company_admin {
        return Err(Failure::forbidden());
    }
    search(&query.q, query.page, query.per_page)
}
pub struct CashBank<R>(pub R);
impl<R: CashBankRepository> CashBank<R> {
    pub async fn accounts(&self, actor: &Actor, query: CashQuery) -> Result<Page<CashAccount>, Failure> {
        allowed(actor, &query)?;
        let snapshot = self.0.accounts(actor, &query).await?;
        verify(actor, (query.page, query.per_page), &snapshot, |row| {
            // An overdrawn account has a negative balance.
            let balance = &row.balance_minor;
            (&row.code, balance.parse::<i64>().is_ok_and(|minor| minor.to_string() == *balance))
        })?;
        Ok(snapshot.documents)
    }
    pub async fn movements(&self, actor: &Actor, query: CashQuery) -> Result<Page<CashMovement>, Failure> {
        allowed(actor, &query)?;
        let snapshot = self.0.movements(actor, &query).await?;
        verify(actor, (query.page, query.per_page), &snapshot, |row| {
            let valid = day(&row.date)
                && amount(&row.in_minor)
                && amount(&row.out_minor)
                && row.reconciliation.as_deref().is_none_or(|status| STATUSES.contains(&status));
            ((&row.journal_id, row.line), valid)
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
        },
        ports::Operation,
    };
    fn id(n: u8) -> Id {
        Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"), "id").unwrap()
    }
    struct Fake(Vec<CashMovement>);
    fn page<T>(items: Vec<T>) -> Snapshot<T> {
        let total = Some(items.len() as u64);
        let pagination = PageInfo { page: 1, per_page: 10, more: false, total };
        Snapshot { company_id: id(2), documents: Page { items, pagination } }
    }
    impl CashBankRepository for Fake {
        fn accounts<'a>(&'a self, _: &'a Actor, _: &'a CashQuery) -> Operation<'a, Snapshot<CashAccount>> {
            let row = CashAccount {
                code: "1110".into(),
                name: "Kas".into(),
                active: true,
                balance_minor: "-25".into(),
                reconcilable: true,
            };
            Box::pin(async move { Ok(page(vec![row])) })
        }
        fn movements<'a>(&'a self, _: &'a Actor, _: &'a CashQuery) -> Operation<'a, Snapshot<CashMovement>> {
            Box::pin(async move { Ok(page(self.0.clone())) })
        }
    }
    fn actor() -> Actor {
        Actor { id: id(1), company: id(2), company_admin: true }
    }
    fn query(company: u8) -> CashQuery {
        CashQuery { company: id(company), q: String::new(), page: 1, per_page: 10 }
    }
    fn line(number: u32) -> CashMovement {
        CashMovement {
            journal_id: id(3),
            line: number,
            date: "2026-12-25".into(),
            description: "Pindah kas".into(),
            account_code: "1110".into(),
            account_name: "Kas".into(),
            in_minor: "100".into(),
            out_minor: "0".into(),
            reconciliation: Some("cocok".into()),
        }
    }
    #[tokio::test]
    async fn both_lines_of_a_transfer_are_kept_and_doubtful_rows_refused() {
        let read = |rows| async move { CashBank(Fake(rows)).movements(&actor(), query(2)).await.map_err(|e| e.code) };
        assert_eq!(read(vec![line(1), line(2)]).await.unwrap().items.len(), 2);
        assert_eq!(read(vec![line(1), line(1)]).await.unwrap_err(), "unavailable");
        let unknown = CashMovement { reconciliation: Some("lain".into()), ..line(1) };
        assert_eq!(read(vec![unknown]).await.unwrap_err(), "unavailable");
    }
    #[tokio::test]
    async fn another_company_or_a_viewer_reads_nothing() {
        let case = CashBank(Fake(vec![]));
        assert_eq!(case.accounts(&actor(), query(2)).await.unwrap().items[0].balance_minor, "-25");
        assert_eq!(case.accounts(&actor(), query(9)).await.unwrap_err().code, "forbidden");
        let viewer = Actor { company_admin: false, ..actor() };
        assert_eq!(case.movements(&viewer, query(2)).await.unwrap_err().code, "forbidden");
    }
}
