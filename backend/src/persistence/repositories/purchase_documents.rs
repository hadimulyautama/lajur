use crate::business::{
    models::{
        Actor, Id,
        purchase_documents::{AssetDocument, AssetQuery, PaymentSnapshot, Query, Snapshot},
    },
    ports::{Operation, purchase_documents::PurchaseDocumentsRepository},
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
impl PurchaseDocumentsRepository for Repository {
    fn list<'a>(&'a self, actor: &'a Actor, query: &'a Query) -> Operation<'a, Snapshot> {
        Box::pin(async move {
            self.dao
                .call(
                    &self.identity,
                    &self.guard,
                    actor,
                    Rpc::PurchaseDocumentsRead,
                    None,
                    json!({"kind":query.kind.as_str(),"q":query.q,"status":query.status.as_str(),"page":query.page,"per_page":query.per_page}),
                )
                .await
        })
    }
    fn assets<'a>(
        &'a self,
        actor: &'a Actor,
        query: &'a AssetQuery,
    ) -> Operation<'a, Snapshot<AssetDocument>> {
        Box::pin(async move {
            self.dao
                .call(
                    &self.identity,
                    &self.guard,
                    actor,
                    Rpc::AssetDocumentsRead,
                    None,
                    json!({"stage":query.stage.as_str(),"q":query.q,"status":query.status.as_str(),"page":query.page,"per_page":query.per_page}),
                )
                .await
        })
    }
    fn payments<'a>(&'a self, actor: &'a Actor, id: &'a Id) -> Operation<'a, PaymentSnapshot> {
        Box::pin(async move {
            self.dao
                .call(&self.identity, &self.guard, actor, Rpc::PurchasePaymentsRead, None, json!({"id":id}))
                .await
        })
    }
}
