use crate::business::{
    models::{
        Actor,
        reads::Snapshot,
        sales_documents::{SalesDocument, SalesQuery},
    },
    ports::{Operation, sales_documents::SalesDocumentsRepository},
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
impl SalesDocumentsRepository for Repository {
    fn list<'a>(&'a self, actor: &'a Actor, query: &'a SalesQuery) -> Operation<'a, Snapshot<SalesDocument>> {
        let stage = query.filter.stage.as_str();
        let payload = json!({
            "stage": stage, "status": query.filter.status, "q": query.q,
            "page": query.page, "per_page": query.per_page,
        });
        Box::pin(async move {
            self.dao
                .call(&self.identity, &self.guard, actor, Rpc::SalesDocumentsRead, Some(stage), payload)
                .await
        })
    }
}
