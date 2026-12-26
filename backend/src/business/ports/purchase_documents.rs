use super::Operation;
use crate::business::models::{
    Actor, Id,
    purchase_documents::{AssetDocument, AssetQuery, PaymentSnapshot, Query, Snapshot},
};
pub trait PurchaseDocumentsRepository: Send + Sync {
    fn list<'a>(&'a self, actor: &'a Actor, query: &'a Query) -> Operation<'a, Snapshot>;
    fn assets<'a>(
        &'a self,
        actor: &'a Actor,
        query: &'a AssetQuery,
    ) -> Operation<'a, Snapshot<AssetDocument>>;
    fn payments<'a>(&'a self, actor: &'a Actor, id: &'a Id) -> Operation<'a, PaymentSnapshot>;
}
