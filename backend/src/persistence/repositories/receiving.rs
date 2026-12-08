use crate::business::{
    models::{
        Actor, Applied, Preview, ValidatedCommand,
        reads::{ReadKind, ReadQuery, ReadReply},
    },
    ports::{Operation, ReceivingRepository},
};
use crate::persistence::dao::receiving::{Dao, DbIdentity, Rpc, StartGuard, unavailable};
use serde_json::json;
use std::sync::Arc;
pub struct Repository {
    dao: Arc<Dao>,
    identity: DbIdentity,
    guard: StartGuard,
}
impl Repository {
    pub(crate) fn new(dao: Arc<Dao>, identity: DbIdentity, guard: StartGuard) -> Self {
        Self {
            dao,
            identity,
            guard,
        }
    }
}
impl ReceivingRepository for Repository {
    fn read<'a>(&'a self, actor: &'a Actor, query: &'a ReadQuery) -> Operation<'a, ReadReply> {
        Box::pin(async move {
            let payload = json!({"company_id":query.company.as_str(),"id":query.id.as_ref().map(|i|i.as_str()),
                "order_id":query.order.as_ref().map(|i|i.as_str()),"q":query.q,"page":query.page,
                "per_page":query.per_page,"kind":query.choice_kind,"selected":query.selected});
            let kind = Some(query.kind.as_str());
            Ok(match query.kind {
                ReadKind::Orders => ReadReply::Orders(
                    self.dao
                        .call(&self.identity, &self.guard, actor, Rpc::Read, kind, payload)
                        .await?,
                ),
                ReadKind::Order => ReadReply::Order(
                    self.dao
                        .call(&self.identity, &self.guard, actor, Rpc::Read, kind, payload)
                        .await?,
                ),
                ReadKind::Choices => ReadReply::Choices(
                    self.dao
                        .call(&self.identity, &self.guard, actor, Rpc::Read, kind, payload)
                        .await?,
                ),
                ReadKind::Receipts => ReadReply::Receipts(
                    self.dao
                        .call(&self.identity, &self.guard, actor, Rpc::Read, kind, payload)
                        .await?,
                ),
                ReadKind::Receipt => ReadReply::Receipt(
                    self.dao
                        .call(&self.identity, &self.guard, actor, Rpc::Read, kind, payload)
                        .await?,
                ),
                ReadKind::History => ReadReply::History(
                    self.dao
                        .call(&self.identity, &self.guard, actor, Rpc::Read, kind, payload)
                        .await?,
                ),
                ReadKind::Request => ReadReply::Request(
                    self.dao
                        .call(&self.identity, &self.guard, actor, Rpc::Read, kind, payload)
                        .await?,
                ),
            })
        })
    }
    fn preview<'a>(
        &'a self,
        actor: &'a Actor,
        command: &'a ValidatedCommand,
    ) -> Operation<'a, Preview> {
        Box::pin(async move {
            let payload = serde_json::to_value(command.command()).map_err(|_| unavailable())?;
            self.dao
                .call(
                    &self.identity,
                    &self.guard,
                    actor,
                    Rpc::Preview,
                    None,
                    payload,
                )
                .await
        })
    }
    fn apply<'a>(
        &'a self,
        actor: &'a Actor,
        command: &'a ValidatedCommand,
    ) -> Operation<'a, Applied> {
        Box::pin(async move {
            let payload = serde_json::to_value(command.command()).map_err(|_| unavailable())?;
            self.dao
                .call(
                    &self.identity,
                    &self.guard,
                    actor,
                    Rpc::Apply,
                    None,
                    payload,
                )
                .await
        })
    }
}
