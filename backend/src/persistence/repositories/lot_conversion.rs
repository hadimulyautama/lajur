//! Typed adapter using the genuine-principal shared transaction boundary.
use crate::business::{models::{Actor,lot_conversion::*,advances::Outcome,purchasing::Applied,
    reads::{Page,Choice},purchasing_reads::HistoryEntry},ports::{Operation,lot_conversion::LotConversionRepository}};
use crate::persistence::dao::receiving::{Dao,DbIdentity,StartGuard,Rpc,unavailable};
use serde_json::json;
use std::sync::Arc;
pub struct Repository {dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard}
impl Repository {pub(crate) fn new(dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard)->Self {Self{dao,identity,guard}}}
impl LotConversionRepository for Repository {
    fn preview<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Preview> {Box::pin(async move {
        self.dao.call(&self.identity,&self.guard,actor,Rpc::LotConversionPreview,None,serde_json::to_value(p.command()).map_err(|_|unavailable())?).await
    })}
    fn apply<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Applied> {Box::pin(async move {
        self.dao.call(&self.identity,&self.guard,actor,Rpc::LotConversionApply,None,serde_json::to_value(p.command()).map_err(|_|unavailable())?).await
    })}
    fn cancel<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Outcome> {Box::pin(async move {
        self.dao.call(&self.identity,&self.guard,actor,Rpc::LotConversionCancel,None,serde_json::to_value(p.command()).map_err(|_|unavailable())?).await
    })}
    fn read<'a>(&'a self,actor:&'a Actor,q:&'a ValidatedRead)->Operation<'a,ReadReply> {Box::pin(async move {
        let q=q.query();let payload=json!({"company_id":q.company,"id":q.id,"document_revision":q.document_revision,"warehouse_id":q.warehouse_id,"product_id":q.product_id,"q":q.q,"page":q.page,"per_page":q.per_page});
        macro_rules! read {($ty:ty,$variant:ident)=>{ReadReply::$variant(self.dao.call::<$ty>(&self.identity,&self.guard,actor,Rpc::LotConversionRead,Some(q.kind.as_str()),payload).await?)}}
        Ok(match q.kind {ReadKind::Lots=>read!(Page<Lot>,Lots),ReadKind::Warehouses=>read!(Page<Choice>,Warehouses),ReadKind::Products=>read!(Page<Choice>,Products),ReadKind::Accounts=>read!(Page<Choice>,Accounts),ReadKind::Formulas=>read!(Page<Choice>,Formulas),ReadKind::Formula=>read!(Formula,Formula),ReadKind::Documents=>read!(Page<Summary>,Documents),ReadKind::Detail=>read!(Detail,Detail),ReadKind::History=>read!(Page<HistoryEntry>,History),ReadKind::Request=>read!(Outcome,Request)})
    })}
    fn availability<'a>(&'a self,actor:&'a Actor,q:&'a ValidatedAvailability)->Operation<'a,AvailabilityReply>{Box::pin(async move{
        let q=q.query();let payload=json!({"company_id":q.company,"warehouse_id":q.warehouse,"date":q.date,
            "manufactured_product_id":q.formula,"formula_revision":q.formula_revision,"product_id":q.product,"q":q.q,"page":q.page,"per_page":q.per_page});
        if q.product.is_some(){Ok(AvailabilityReply::Lots(self.dao.call::<Page<Lot>>(&self.identity,&self.guard,actor,Rpc::ConversionAvailabilityRead,Some("lots"),payload).await?))}
        else{Ok(AvailabilityReply::Summary(self.dao.call::<AvailabilitySnapshot>(&self.identity,&self.guard,actor,Rpc::ConversionAvailabilityRead,Some("summary"),payload).await?))}
    })}

}
