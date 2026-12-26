use crate::business::{
    models::{
        Actor, Failure, Id,
        expenses::{
            Expense, ExpenseQuery, Payees, Prepaid, PrepaidQuery, Schedule, ScheduleQuery,
        },
        reads::Snapshot,
    },
    ports::{Operation, expenses::ExpensesRepository},
};
use crate::persistence::dao::receiving::{Dao, DbIdentity, Rpc, StartGuard};
use serde_json::{Value, json};
use std::sync::Arc;
pub struct Repository {
    dao: Arc<Dao>,
    identity: DbIdentity,
    guard: StartGuard,
}
impl Repository {
    pub(crate) fn new(dao: Arc<Dao>, identity: DbIdentity, guard: StartGuard) -> Self {
        Self { dao, identity, guard }
    }
    async fn read<T: serde::de::DeserializeOwned>(
        &self,
        actor: &Actor,
        kind: &str,
        payload: Value,
    ) -> Result<T, Failure> {
        self.dao
            .call(&self.identity, &self.guard, actor, Rpc::ExpensesRead, Some(kind), payload)
            .await
    }
}
impl ExpensesRepository for Repository {
    fn documents<'a>(&'a self, actor: &'a Actor, query: &'a ExpenseQuery) -> Operation<'a, Snapshot<Expense>> {
        let payload = json!({
            "q": query.q, "status": query.status.as_str(), "kind": query.kind.as_str(),
            "order": query.order.as_str(), "from": query.from, "to": query.to,
            "payee": query.payee, "page": query.page, "per_page": query.per_page,
        });
        Box::pin(async move { self.read(actor, "documents", payload).await })
    }
    fn schedules<'a>(&'a self, actor: &'a Actor, query: &'a ScheduleQuery) -> Operation<'a, Snapshot<Schedule>> {
        let payload = json!({
            "q": query.q, "status": query.status.as_str(),
            "page": query.page, "per_page": query.per_page,
        });
        Box::pin(async move { self.read(actor, "schedules", payload).await })
    }
    fn prepaid<'a>(&'a self, actor: &'a Actor, query: &'a PrepaidQuery) -> Operation<'a, Snapshot<Prepaid>> {
        let payload = json!({"q": query.q, "page": query.page, "per_page": query.per_page});
        Box::pin(async move { self.read(actor, "prepaid", payload).await })
    }
    fn payees<'a>(&'a self, actor: &'a Actor, selected: Option<&'a Id>) -> Operation<'a, Payees> {
        let payload = json!({"selected": selected});
        Box::pin(async move { self.read(actor, "payees", payload).await })
    }
}
