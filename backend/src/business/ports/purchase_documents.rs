use super::Operation;
use crate::business::models::{
    Actor,
    purchase_documents::{Query, Snapshot},
};
pub trait PurchaseDocumentsRepository: Send + Sync {
    fn list<'a>(&'a self, actor: &'a Actor, query: &'a Query) -> Operation<'a, Snapshot>;
}
