//! Reuses genuine-principal DAO and the already installed policy metadata writer.
use std::sync::Arc;
use crate::business::{models::{Actor,Failure,Id,purchase_policy::*},ports::{Operation,purchase_policy::PurchasePolicyRepository}};
use crate::persistence::dao::receiving::{Dao,DbIdentity,StartGuard,Rpc,unavailable};
pub struct Repository{dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard}
impl Repository{pub(crate) fn new(dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard)->Self{Self{dao,identity,guard}}}
fn state(a:&Actor,s:&State)->Result<(),Failure>{if s.company_id!=a.company||s.revision>1_000_000||!s.can_edit{return Err(unavailable())}Ok(())}
fn receipt(a:&Actor,k:&Id,r:&Receipt)->Result<(),Failure>{if r.company_id!=a.company||r.request_id!=*k||r.committed_revision==0||r.committed_revision>r.revision||r.revision>1_000_000||!r.can_edit{return Err(unavailable())}Ok(())}
impl PurchasePolicyRepository for Repository{
 fn read<'a>(&'a self,a:&'a Actor)->Operation<'a,State>{Box::pin(async move{let r=self.dao.call(&self.identity,&self.guard,a,Rpc::PurchasePolicyRead,None,serde_json::json!({})).await?;state(a,&r)?;Ok(r)})}
 fn apply<'a>(&'a self,a:&'a Actor,p:&'a Validated)->Operation<'a,Receipt>{Box::pin(async move{let r=self.dao.call(&self.identity,&self.guard,a,Rpc::PurchasePolicyApply,None,serde_json::to_value(p.command()).map_err(|_|unavailable())?).await?;receipt(a,&p.command().request_id,&r)?;Ok(r)})}
 fn status<'a>(&'a self,a:&'a Actor,k:&'a Id)->Operation<'a,Status>{Box::pin(async move{let r=self.dao.call(&self.identity,&self.guard,a,Rpc::PurchasePolicyStatus,None,serde_json::json!({"request_id":k})).await?;match &r{Status::Committed{receipt:r}=>receipt(a,k,r)?,Status::NotFound{policy:p}=>state(a,p)?};Ok(r)})}
}

impl crate::business::ports::purchase_policy::PurchaseDefaultsRepository for Repository{
 fn apply_defaults<'a>(&'a self,a:&'a Actor,p:&'a ValidatedDefaults)->Operation<'a,DefaultReceipt>{
  Box::pin(async move{
   let command=p.command();
   let r:DefaultReceipt=self.dao.call(&self.identity,&self.guard,a,Rpc::PurchaseDefaultsApply,None,serde_json::to_value(command).map_err(|_|unavailable())?).await?;
   if r.company_id!=a.company||r.request_id!=command.request_id||r.revision!=command.base_revision+1{return Err(unavailable())}
   Ok(r)
  })
 }
}

impl crate::business::ports::purchase_policy::SupplierCreditDefaultRepository for Repository{
 fn read_credit_default<'a>(&'a self,a:&'a Actor)->Operation<'a,CreditDefault>{
  Box::pin(async move{
   let r:CreditDefault=self.dao.call(&self.identity,&self.guard,a,Rpc::SupplierCreditDefaultRead,None,serde_json::json!({})).await?;
   if r.company_id!=a.company||r.revision>1_000_000||(r.revision==0)!=r.account.is_none()||r.valid!=r.issue.is_none()||(r.revision==0)!=(r.issue==Some(CreditIssue::SetupRequired))||(r.valid&&r.account.is_none()){return Err(unavailable())}
   Ok(r)
  })
 }
 fn apply_credit_default<'a>(&'a self,a:&'a Actor,p:&'a ValidatedCreditDefault)->Operation<'a,DefaultReceipt>{
  Box::pin(async move{
   let command=p.command();
   let r:DefaultReceipt=self.dao.call(&self.identity,&self.guard,a,Rpc::SupplierCreditDefaultApply,None,serde_json::to_value(command).map_err(|_|unavailable())?).await?;
   if r.company_id!=a.company||r.request_id!=command.request_id||r.revision!=command.base_revision+1{return Err(unavailable())}
   Ok(r)
  })
 }
}
