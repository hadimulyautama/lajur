use super::Operation;
use crate::business::models::{
    Actor,
    reads::Snapshot,
    sales_documents::{SalesDocument, SalesQuery},
};
pub trait SalesDocumentsRepository: Send + Sync {
    fn list<'a>(&'a self, actor: &'a Actor, query: &'a SalesQuery) -> Operation<'a, Snapshot<SalesDocument>>;
}
