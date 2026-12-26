//! Typed adapter over the existing genuine-principal DAO; no second writer.
use std::sync::Arc;
use crate::business::{
    models::{Actor,purchasing::Applied,advances::Outcome,direct_goods_money::{Validated,Preview,ValidatedRead,ReadReply,ReadKind,Defaults}},
    ports::{Operation,direct_goods_money::DirectGoodsMoneyRepository},
};
use crate::persistence::dao::receiving::{Dao,DbIdentity,StartGuard,Rpc,unavailable};
pub struct Repository{dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard}
impl Repository {
    pub(crate)fn new(dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard)->Self{Self{dao,identity,guard}}
}
impl DirectGoodsMoneyRepository for Repository {
    fn preview<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Preview>{
        Box::pin(async move{self.dao.call(&self.identity,&self.guard,actor,Rpc::SupplierMoneyPreview,None,
            serde_json::to_value(p.command()).map_err(|_|unavailable())?).await})
    }
    fn apply<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Applied>{
        Box::pin(async move{self.dao.call(&self.identity,&self.guard,actor,Rpc::SupplierMoneyApply,None,
            serde_json::to_value(p.command()).map_err(|_|unavailable())?).await})
    }
    fn cancel<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Outcome>{
        Box::pin(async move{self.dao.call(&self.identity,&self.guard,actor,Rpc::SupplierMoneyCancel,None,
            serde_json::to_value(p.command()).map_err(|_|unavailable())?).await})
    }
    fn read<'a>(&'a self,actor:&'a Actor,q:&'a ValidatedRead)->Operation<'a,ReadReply>{
        Box::pin(async move{
            let q=q.query();
            let payload=serde_json::json!({"company_id":q.company,"id":null,"supplier_id":q.supplier,
                "document_kind":null,"q":q.q,"page":q.page,"per_page":q.per_page});
            match q.kind {
                ReadKind::PaidAdvances=>Ok(ReadReply::PaidAdvances(
                    self.dao.call(&self.identity,&self.guard,actor,Rpc::SupplierMoneyRead,Some(q.kind.as_str()),payload).await?)),
                ReadKind::Defaults=>{
                    let v:Defaults=self.dao.call(&self.identity,&self.guard,actor,Rpc::SupplierMoneyRead,Some(q.kind.as_str()),payload).await?;
                    match (&v.purchase_defaults,&v.purchase_defaults_issue){
                        (Some(p),None)if p.company_id==actor.company&&(1..=1_000_000).contains(&p.revision)=>{},
                        (None,Some(_))=>{},
                        _=>return Err(unavailable()),
                    }
                    Ok(ReadReply::Defaults(v))
                }
            }
        })
    }
}
