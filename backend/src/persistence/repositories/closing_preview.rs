use crate::business::{models::{Actor,closing_preview::{Query,Snapshot}},ports::{Operation,closing_preview::ClosingRepository}};
use crate::persistence::dao::receiving::{Dao,DbIdentity,Rpc,StartGuard};
use serde_json::json;
use std::sync::Arc;
pub struct Repository{dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard}
impl Repository{pub(crate)fn new(dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard)->Self{Self{dao,identity,guard}}}
impl ClosingRepository for Repository {
 fn snapshot<'a>(&'a self,actor:&'a Actor,q:&'a Query,from:&'a str,to:&'a str)->Operation<'a,Snapshot>{Box::pin(async move{
 self.dao.call(&self.identity,&self.guard,actor,Rpc::ClosingPreviewRead,None,json!({"company_id":q.company.as_str(),"from":from,"to":to,"page":q.page,"account_page":q.account_page,"per_page":q.per_page})).await
 })}
}
