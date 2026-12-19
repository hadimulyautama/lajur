use crate::business::{models::{Actor,canonical_reports::{Query,Snapshot}},ports::{Operation,canonical_reports::ReportsRepository}};
use crate::persistence::dao::receiving::{Dao,DbIdentity,Rpc,StartGuard};
use serde_json::json;use std::sync::Arc;
pub struct Repository{dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard}
impl Repository{pub(crate)fn new(dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard)->Self{Self{dao,identity,guard}}}
impl ReportsRepository for Repository{fn snapshot<'a>(&'a self,a:&'a Actor,q:&'a Query)->Operation<'a,Snapshot>{Box::pin(async move{
 self.dao.call(&self.identity,&self.guard,a,Rpc::CanonicalReportsRead,None,json!({"company_id":a.company,"kind":q.kind,"from":q.from,"to":q.to,"q":q.q,"page":q.page,"per_page":q.per_page})).await
})}}
