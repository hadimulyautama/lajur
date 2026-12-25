//! Actual canonical77 adapter through the existing verified principal/lease.
use crate::business::{models::{Actor,Id,asset_receipt::*},ports::{Operation,asset_receipt::AssetReceiptRepository}};
use crate::persistence::dao::receiving::{Dao,DbIdentity,Rpc,StartGuard};
use serde_json::json;use std::sync::Arc;
pub struct Repository{dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard}
impl Repository{pub(crate)fn new(dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard)->Self{Self{dao,identity,guard}}}
impl AssetReceiptRepository for Repository{
 fn context<'a>(&'a self,a:&'a Actor,id:&'a Id)->Operation<'a,Context>{Box::pin(async move{self.dao.call(&self.identity,&self.guard,a,Rpc::PurchaseRead,Some("asset_receipt_context"),json!({"company_id":a.company,"document_id":id})).await})}
 fn choices<'a>(&'a self,a:&'a Actor,id:&'a Id,kind:&'a str,q:&'a str,page:u32)->Operation<'a,Choices>{Box::pin(async move{self.dao.call(&self.identity,&self.guard,a,Rpc::PurchaseRead,Some("asset_receipt_choices"),json!({"company_id":a.company,"document_id":id,"account_kind":kind,"q":q,"page":page})).await})}
 fn preview<'a>(&'a self,a:&'a Actor,c:&'a Validated)->Operation<'a,Preview>{Box::pin(async move{self.dao.call(&self.identity,&self.guard,a,Rpc::PurchasePreview,None,json!(c.command())).await})}
 fn apply<'a>(&'a self,a:&'a Actor,c:&'a Validated)->Operation<'a,Applied>{Box::pin(async move{self.dao.call(&self.identity,&self.guard,a,Rpc::PurchaseApply,None,json!(c.command())).await})}
}
