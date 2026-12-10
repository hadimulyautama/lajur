//! Typed adapter only; one genuine-principal DAO transaction and canonical writer.
use crate::business::{models::{Actor,sales_returns::*,reads::{Page,Choice}},ports::{Operation,sales_returns::SalesReturnsRepository}};
use crate::persistence::dao::receiving::{Dao,DbIdentity,StartGuard,Rpc,unavailable};
use serde_json::json;
use std::sync::Arc;
pub struct Repository{dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard}
impl Repository{pub(crate)fn new(dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard)->Self{Self{dao,identity,guard}}}
impl SalesReturnsRepository for Repository{
 fn preview<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Preview>{Box::pin(async move{self.dao.call(&self.identity,&self.guard,actor,Rpc::SalesReturnPreview,None,serde_json::to_value(p.command()).map_err(|_|unavailable())?).await})}
 fn apply<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Applied>{Box::pin(async move{self.dao.call(&self.identity,&self.guard,actor,Rpc::SalesReturnApply,None,serde_json::to_value(p.command()).map_err(|_|unavailable())?).await})}
 fn status<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Applied>{Box::pin(async move{self.dao.call(&self.identity,&self.guard,actor,Rpc::SalesReturnStatus,None,serde_json::to_value(p.command()).map_err(|_|unavailable())?).await})}
 fn read<'a>(&'a self,actor:&'a Actor,q:&'a ValidatedRead)->Operation<'a,ReadReply>{Box::pin(async move{
  let q=q.query();let payload=json!({"company_id":q.company,"id":q.id,"excluding_document":q.excluding_document,"selected":q.selected,"q":q.q,"status":q.status,"page":q.page,"per_page":q.per_page});
  macro_rules! read{($ty:ty,$variant:ident,$kind:literal)=>{ReadReply::$variant(self.dao.call::<$ty>(&self.identity,&self.guard,actor,Rpc::SalesReturnRead,Some($kind),payload).await?)}}
  Ok(match q.kind{ReadKind::Documents=>read!(Page<Summary>,Documents,"documents"),ReadKind::Sources=>read!(Page<SourceSummary>,Sources,"sources"),ReadKind::Source=>read!(Source,Source,"source"),ReadKind::Document=>read!(Detail,Document,"document"),ReadKind::History=>read!(Page<History>,History,"history"),ReadKind::Choices=>read!(Page<Choice>,Choices,"choices")})
 })}
}
