//! Administrative metadata only, using the existing canonical policy writer.
use crate::business::{models::{Actor,Failure,Id,purchase_policy::*},ports::purchase_policy::PurchasePolicyRepository,services::{authority,input::text}};
pub struct PurchasePolicy<R>(pub R);
pub fn validate(actor:&Actor,p:Command)->Result<Validated,Failure>{
 authority::require_company_admin(actor,&p.company_id)?;
 if p.request_id==p.company_id||p.request_id==actor.id{return Err(Failure::invalid("request_id","Gunakan identitas permintaan baru."))}
 if p.base_revision>=1_000_000{return Err(Failure::invalid("base_revision","Versi kebijakan tidak dapat diperbarui."))}
 text(&p.reason,240,true,"reason")?;
 if p.reason.trim()!=p.reason||p.reason.chars().any(char::is_control){return Err(Failure::invalid("reason","Isi alasan tanpa spasi tepi atau karakter kontrol."))}
 Ok(Validated(p))
}
impl<R:PurchasePolicyRepository> PurchasePolicy<R>{
 pub async fn read(&self,a:&Actor)->Result<State,Failure>{authority::require_company_admin(a,&a.company)?;self.0.read(a).await}
 pub async fn apply(&self,a:&Actor,p:Command)->Result<Receipt,Failure>{let p=validate(a,p)?;self.0.apply(a,&p).await}
 pub async fn status(&self,a:&Actor,key:Id)->Result<Status,Failure>{authority::require_company_admin(a,&a.company)?;self.0.status(a,&key).await}
}
