use crate::business::{
    models::{
        Actor,
        asset_register::{AssetFacts, RegisterQuery},
        reads::Snapshot,
    },
    ports::{Operation, asset_register::AssetRegisterRepository},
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
}
impl AssetRegisterRepository for Repository {
    fn assets<'a>(&'a self, actor: &'a Actor, query: &'a RegisterQuery) -> Operation<'a, Snapshot<AssetFacts>> {
        let payload = json!({"q": query.q, "status": query.status, "page": query.page, "per_page": query.per_page});
        Box::pin(async move {
            self.dao
                .call(&self.identity, &self.guard, actor, Rpc::AssetRegisterRead, None, payload)
                .await
        })
    }
}
