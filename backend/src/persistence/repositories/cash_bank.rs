use crate::business::{
    models::{
        Actor, Failure,
        cash_bank::{CashAccount, CashMovement, CashQuery},
        reads::Snapshot,
    },
    ports::{Operation, cash_bank::CashBankRepository},
};
use crate::persistence::dao::receiving::{Dao, DbIdentity, Rpc, StartGuard};
use serde_json::json;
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
    async fn read<T: serde::de::DeserializeOwned>(&self, actor: &Actor, kind: &str, query: &CashQuery) -> Result<T, Failure> {
        let payload = json!({"q": query.q, "page": query.page, "per_page": query.per_page});
        self.dao
            .call(&self.identity, &self.guard, actor, Rpc::CashBankRead, Some(kind), payload)
            .await
    }
}
impl CashBankRepository for Repository {
    fn accounts<'a>(&'a self, actor: &'a Actor, query: &'a CashQuery) -> Operation<'a, Snapshot<CashAccount>> {
        Box::pin(async move { self.read(actor, "accounts", query).await })
    }
    fn movements<'a>(&'a self, actor: &'a Actor, query: &'a CashQuery) -> Operation<'a, Snapshot<CashMovement>> {
        Box::pin(async move { self.read(actor, "movements", query).await })
    }
}
