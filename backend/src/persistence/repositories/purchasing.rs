use crate::business::{
    models::{
        Actor,
        purchasing::{Applied, Preview, Validated},
        purchasing_reads::{ReadKind, ReadReply, ValidatedRead},
    },
    ports::{
        Operation,
        purchasing::{PurchasingReader, PurchasingRepository},
    },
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
impl PurchasingRepository for Repository {
    fn preview<'a>(&'a self, actor: &'a Actor, command: &'a Validated) -> Operation<'a, Preview> {
        Box::pin(async move {
            self.dao
                .call(
                    &self.identity,
                    &self.guard,
                    actor,
                    Rpc::PurchasePreview,
                    None,
                    serde_json::to_value(command.command()).map_err(|_| unavailable())?,
                )
                .await
        })
    }
    fn apply<'a>(&'a self, actor: &'a Actor, command: &'a Validated) -> Operation<'a, Applied> {
        Box::pin(async move {
            self.dao
                .call(
                    &self.identity,
                    &self.guard,
                    actor,
                    Rpc::PurchaseApply,
                    None,
                    serde_json::to_value(command.command()).map_err(|_| unavailable())?,
                )
                .await
        })
    }
}
impl PurchasingReader for Repository {
    fn read<'a>(
        &'a self,
        actor: &'a Actor,
        checked: &'a ValidatedRead,
    ) -> Operation<'a, ReadReply> {
        Box::pin(async move {
            let q = checked.query();
            let payload = json!({"company_id":q.company.as_str(),"id":q.id.as_ref().map(|v|v.as_str()),"document_kind":q.document_kind,
            "account_kind":q.account_kind.map(|v|v.as_str()),"selected":q.selected,"q":q.q,"page":q.page,"per_page":q.per_page,"as_of":null});
            let kind = Some(q.kind.as_str());
            macro_rules! call {
                ($ty:ident) => {
                    ReadReply::$ty(
                        self.dao
                            .call(
                                &self.identity,
                                &self.guard,
                                actor,
                                Rpc::PurchaseRead,
                                kind,
                                payload,
                            )
                            .await?,
                    )
                };
            }
            Ok(match q.kind {
                ReadKind::Sources => call!(Sources),
                ReadKind::Source => call!(Source),
                ReadKind::Choices => call!(Choices),
                ReadKind::Documents => call!(Documents),
                ReadKind::Document => call!(Document),
                ReadKind::History => call!(History),
                ReadKind::Payments => call!(Payments),
                ReadKind::Request => call!(Request),
            })
        })
    }
}
