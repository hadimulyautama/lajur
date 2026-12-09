use crate::business::{models::{Actor,advances::*,purchasing::Applied,reads::{Page,Choice}},ports::{Operation,advances::AdvancesRepository}};
use crate::persistence::dao::receiving::{Dao,DbIdentity,StartGuard,Rpc,unavailable};
use std::sync::Arc;
use serde_json::json;
pub struct Repository{dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard}
impl Repository{pub(crate)fn new(dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard)->Self{Self{dao,identity,guard}}}
impl AdvancesRepository for Repository{
 fn preview<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Preview>{Box::pin(async move{
  self.dao.call(&self.identity,&self.guard,actor,Rpc::AdvancePreview,None,serde_json::to_value(p.command()).map_err(|_|unavailable())?).await
 })}
 fn apply<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Applied>{Box::pin(async move{
  self.dao.call(&self.identity,&self.guard,actor,Rpc::AdvanceApply,None,serde_json::to_value(p.command()).map_err(|_|unavailable())?).await
 })}
 fn cancel<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Outcome>{Box::pin(async move{
  self.dao.call(&self.identity,&self.guard,actor,Rpc::AdvanceCancel,None,serde_json::to_value(p.command()).map_err(|_|unavailable())?).await
 })}
 fn read<'a>(&'a self,actor:&'a Actor,q:&'a ValidatedRead)->Operation<'a,ReadReply>{Box::pin(async move{
  let q=q.query();let payload=json!({"company_id":q.company.as_str(),"id":q.id.as_ref().map(|v|v.as_str()),"order_id":q.order_id.as_ref().map(|v|v.as_str()),"document_kind":q.document_kind,"account_kind":q.account_kind,"q":q.q,"page":q.page,"per_page":q.per_page});
  macro_rules! read{($ty:ty,$variant:ident)=>{ReadReply::$variant(self.dao.call::<$ty>(&self.identity,&self.guard,actor,Rpc::AdvanceRead,Some(q.kind.as_str()),payload).await?)}}
  Ok(match q.kind{ReadKind::Order=>read!(Order,Order),ReadKind::Documents=>read!(Page<Summary>,Documents),ReadKind::Detail=>read!(Detail,Detail),ReadKind::History=>read!(Page<History>,History),ReadKind::Accounts=>read!(Page<Choice>,Accounts),ReadKind::Invoices=>read!(Page<Invoice>,Invoices),ReadKind::Invoice=>read!(Invoice,Invoice),ReadKind::Request=>read!(Outcome,Request)})
 })}
}
