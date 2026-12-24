//! Typed adapter over the shared DAO and genuine-principal transaction boundary.
use crate::business::{models::{Actor,supplier_money::*,advances::Outcome,purchasing::Applied,reads::{Page,Choice},purchasing_reads::HistoryEntry},ports::{Operation,supplier_money::SupplierMoneyRepository}};
use crate::persistence::dao::receiving::{Dao,DbIdentity,StartGuard,Rpc,unavailable};
use serde_json::json;
use std::sync::Arc;
pub struct Repository {dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard}
impl Repository {pub(crate)fn new(dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard)->Self {Self{dao,identity,guard}}}
impl SupplierMoneyRepository for Repository {
 fn preview<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Preview> {Box::pin(async move {self.dao.call(&self.identity,&self.guard,actor,Rpc::SupplierMoneyPreview,None,serde_json::to_value(p.command()).map_err(|_|unavailable())?).await})}
 fn apply<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Applied> {Box::pin(async move {self.dao.call(&self.identity,&self.guard,actor,Rpc::SupplierMoneyApply,None,serde_json::to_value(p.command()).map_err(|_|unavailable())?).await})}
 fn cancel<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Outcome> {Box::pin(async move {self.dao.call(&self.identity,&self.guard,actor,Rpc::SupplierMoneyCancel,None,serde_json::to_value(p.command()).map_err(|_|unavailable())?).await})}
 fn read<'a>(&'a self,actor:&'a Actor,q:&'a ValidatedRead)->Operation<'a,ReadReply> {Box::pin(async move {
  let q=q.query();let payload=json!({"company_id":q.company,"id":q.id,"supplier_id":q.supplier,"document_kind":q.document_kind,"q":q.q,"page":q.page,"per_page":q.per_page});
  macro_rules! read {($ty:ty,$variant:ident)=>{ReadReply::$variant(self.dao.call::<$ty>(&self.identity,&self.guard,actor,Rpc::SupplierMoneyRead,Some(q.kind.as_str()),payload).await?)}}
  Ok(match q.kind {ReadKind::Advances=>read!(Page<Advance>,Advances),ReadKind::Invoices=>read!(Page<Invoice>,Invoices),ReadKind::Suppliers=>read!(Page<Choice>,Suppliers),ReadKind::Accounts=>read!(Page<Choice>,Accounts),ReadKind::Documents=>read!(Page<Summary>,Documents),ReadKind::Detail=>read!(MoneyDetail,Detail),ReadKind::History=>read!(Page<HistoryEntry>,History),ReadKind::Request=>read!(Outcome,Request)})
 })}
}
