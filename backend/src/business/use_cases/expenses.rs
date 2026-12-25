//! Read-only expense lists for one verified company.
use crate::business::{
    models::{
        Actor, Failure, Id,
        expenses::{
            Expense, ExpenseQuery, Payees, Prepaid, PrepaidQuery, Schedule, ScheduleQuery,
        },
        reads::Page,
    },
    ports::expenses::ExpensesRepository,
    services::listing::{amount, day, search, verify},
};

fn allowed(actor: &Actor, company: &Id) -> Result<(), Failure> {
    if actor.company != *company || !actor.company_admin {
        return Err(Failure::forbidden());
    }
    Ok(())
}
fn signed(value: &str) -> bool {
    value.parse::<i64>().is_ok_and(|minor| minor.to_string() == value)
}
pub struct Expenses<R>(pub R);
impl<R: ExpensesRepository> Expenses<R> {
    pub async fn documents(&self, actor: &Actor, query: ExpenseQuery) -> Result<Page<Expense>, Failure> {
        allowed(actor, &query.company)?;
        search(&query.q, query.page, query.per_page)?;
        for date in [&query.from, &query.to].into_iter().flatten() {
            if !day(date) {
                return Err(Failure::invalid("date", "Tanggal filter tidak sah."));
            }
        }
        // ISO dates compare in calendar order.
        if let (Some(from), Some(to)) = (&query.from, &query.to)
            && from > to
        {
            return Err(Failure::invalid("date", "Tanggal awal tidak boleh melewati tanggal akhir."));
        }
        let snapshot = self.0.documents(actor, &query).await?;
        verify(actor, (query.page, query.per_page), &snapshot, |row| {
            let status = query.status.as_str();
            let kind = if row.recurring { "berulang" } else { "sekali" };
            let valid = (status == "semua" || status == row.status)
                && (query.kind.as_str() == "semua" || query.kind.as_str() == kind)
                && day(&row.date)
                && [&row.total_minor, &row.paid_minor, &row.remaining_minor]
                    .into_iter()
                    .all(|value| signed(value));
            (&row.id, valid)
        })?;
        Ok(snapshot.documents)
    }
    pub async fn schedules(&self, actor: &Actor, query: ScheduleQuery) -> Result<Page<Schedule>, Failure> {
        allowed(actor, &query.company)?;
        search(&query.q, query.page, query.per_page)?;
        let snapshot = self.0.schedules(actor, &query).await?;
        verify(actor, (query.page, query.per_page), &snapshot, |row| {
            let status = query.status.as_str();
            let valid = (status == "semua" || status == row.status)
                && row.amount_minor.as_deref().is_none_or(amount)
                && row.next_date.as_deref().is_none_or(day)
                && row.last_run.as_ref().is_none_or(|run| day(&run.date));
            (&row.id, valid)
        })?;
        Ok(snapshot.documents)
    }
    pub async fn prepaid(&self, actor: &Actor, query: PrepaidQuery) -> Result<Page<Prepaid>, Failure> {
        allowed(actor, &query.company)?;
        search(&query.q, query.page, query.per_page)?;
        let snapshot = self.0.prepaid(actor, &query).await?;
        verify(actor, (query.page, query.per_page), &snapshot, |row| {
            let valid = day(&row.date)
                && row.next_date.as_deref().is_none_or(day)
                && amount(&row.amount_minor)
                && signed(&row.recognized_minor)
                && signed(&row.remaining_minor);
            (&row.id, valid)
        })?;
        Ok(snapshot.documents)
    }
    pub async fn payees(&self, actor: &Actor, company: &Id, selected: Option<Id>) -> Result<Payees, Failure> {
        allowed(actor, company)?;
        let found = self.0.payees(actor, selected.as_ref()).await?;
        if found.company_id != actor.company {
            return Err(Failure::forbidden());
        }
        Ok(found)
    }
}

#[cfg(all(test, feature = "runtime"))]
mod tests {
    use super::*;
    use crate::business::{
        models::{
            expenses::{ExpenseKind, ExpenseOrder, ExpenseStatus},
            reads::{PageInfo, Snapshot},
        },
        ports::Operation,
    };
    use std::sync::atomic::{AtomicUsize, Ordering};

    fn id(n: u8) -> Id {
        Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"), "id").unwrap()
    }
    struct Fake(Expense, Id, AtomicUsize);
    impl Fake {
        fn page<T>(&self, items: Vec<T>) -> Snapshot<T> {
            self.2.fetch_add(1, Ordering::SeqCst);
            let total = Some(items.len() as u64);
            let pagination = PageInfo { page: 1, per_page: 10, more: false, total };
            Snapshot { company_id: self.1.clone(), documents: Page { items, pagination } }
        }
    }
    impl ExpensesRepository for Fake {
        fn documents<'a>(&'a self, _: &'a Actor, _: &'a ExpenseQuery) -> Operation<'a, Snapshot<Expense>> {
            Box::pin(async move { Ok(self.page(vec![self.0.clone()])) })
        }
        fn schedules<'a>(&'a self, _: &'a Actor, _: &'a ScheduleQuery) -> Operation<'a, Snapshot<Schedule>> {
            Box::pin(async move { Ok(self.page(vec![])) })
        }
        fn prepaid<'a>(&'a self, _: &'a Actor, _: &'a PrepaidQuery) -> Operation<'a, Snapshot<Prepaid>> {
            Box::pin(async move { Ok(self.page(vec![])) })
        }
        fn payees<'a>(&'a self, _: &'a Actor, _: Option<&'a Id>) -> Operation<'a, Payees> {
            Box::pin(async move { Ok(Payees { company_id: self.1.clone(), items: vec![] }) })
        }
    }
    fn actor() -> Actor {
        Actor { id: id(1), company: id(2), company_admin: true }
    }
    fn case() -> Expenses<Fake> {
        let row = Expense {
            id: id(3),
            number: "B-1".into(),
            date: "2026-12-25".into(),
            reference: String::new(),
            payees: "Contoh".into(),
            item_count: 1,
            recurring: false,
            status: "lunas".into(),
            total_minor: "60000".into(),
            paid_minor: "60000".into(),
            remaining_minor: "0".into(),
        };
        Expenses(Fake(row, id(2), AtomicUsize::new(0)))
    }
    fn query(status: &str, kind: &str) -> ExpenseQuery {
        ExpenseQuery {
            company: id(2),
            q: String::new(),
            status: ExpenseStatus::parse(status).unwrap(),
            kind: ExpenseKind::parse(kind).unwrap(),
            order: ExpenseOrder::parse("tanggal_desc").unwrap(),
            from: None,
            to: None,
            payee: None,
            page: 1,
            per_page: 10,
        }
    }
    #[tokio::test]
    async fn rows_outside_the_requested_filter_are_refused() {
        assert!(case().documents(&actor(), query("semua", "semua")).await.is_ok());
        assert!(case().documents(&actor(), query("lunas", "sekali")).await.is_ok());
        for (status, kind) in [("draf", "semua"), ("semua", "berulang")] {
            let error = case().documents(&actor(), query(status, kind)).await.unwrap_err();
            assert_eq!(error.code, "unavailable");
        }
        let mut other = case();
        other.0.1 = id(9);
        let error = other.documents(&actor(), query("semua", "semua")).await.unwrap_err();
        assert_eq!(error.code, "forbidden");
        assert_eq!(other.payees(&actor(), &id(2), None).await.unwrap_err().code, "forbidden");
    }
    #[tokio::test]
    async fn access_and_filters_stop_before_persistence() {
        let case = case();
        let mut viewer = actor();
        viewer.company_admin = false;
        assert_eq!(case.documents(&viewer, query("semua", "semua")).await.unwrap_err().code, "forbidden");
        assert_eq!(case.payees(&actor(), &id(9), None).await.unwrap_err().code, "forbidden");
        for (from, to) in [("2026-02-30", "2026-12-01"), ("2026-12-02", "2026-12-01")] {
            let mut query = query("semua", "semua");
            (query.from, query.to) = (Some(from.into()), Some(to.into()));
            assert_eq!(case.documents(&actor(), query).await.unwrap_err().code, "validation");
        }
        let mut wide = query("semua", "semua");
        wide.per_page = 25;
        assert_eq!(case.documents(&actor(), wide).await.unwrap_err().code, "validation");
        assert_eq!(case.0.2.load(Ordering::SeqCst), 0);
    }
}
