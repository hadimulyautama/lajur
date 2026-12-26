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

pub fn validate_defaults(actor:&Actor,p:DefaultCommand)->Result<ValidatedDefaults,Failure>{
 authority::require_company_admin(actor,&p.company_id)?;
 if p.request_id==p.company_id||p.request_id==actor.id{return Err(Failure::invalid("request_id","Gunakan identitas permintaan baru."))}
 if p.base_revision>=1_000_000{return Err(Failure::invalid("base_revision","Versi pemetaan tidak dapat diperbarui."))}
 for (v,field,max) in [(&p.advance_account,"advance_account",80),(&p.payable_account,"payable_account",80),(&p.reason,"reason",240)] {
  text(v,max,true,field)?;
  if v.trim()!=v||v.chars().any(char::is_control){return Err(Failure::invalid(field,"Isi tanpa spasi tepi atau karakter kontrol."))}
 }
 if p.advance_account==p.payable_account{return Err(Failure::invalid("payable_account","Akun uang muka dan utang harus berbeda."))}
 // Account classification, leaf/active state, tenant and revision are checked
 // by the existing canonical metadata writer, never guessed here.
 Ok(ValidatedDefaults(p))
}
impl<R:crate::business::ports::purchase_policy::PurchaseDefaultsRepository> PurchasePolicy<R>{
 pub async fn apply_defaults(&self,a:&Actor,p:DefaultCommand)->Result<DefaultReceipt,Failure>{let p=validate_defaults(a,p)?;self.0.apply_defaults(a,&p).await}
}

pub fn validate_credit_default(actor:&Actor,p:CreditDefaultCommand)->Result<ValidatedCreditDefault,Failure>{
 authority::require_company_admin(actor,&p.company_id)?;
 if p.request_id==p.company_id||p.request_id==actor.id{return Err(Failure::invalid("request_id","Gunakan identitas permintaan baru."))}
 if p.base_revision>=1_000_000{return Err(Failure::invalid("base_revision","Versi pemetaan tidak dapat diperbarui."))}
 for (v,field,max) in [(&p.credit_account,"credit_account",64),(&p.reason,"reason",240)] {
  text(v,max,true,field)?;
  if v.trim()!=v||v.chars().any(char::is_control){return Err(Failure::invalid(field,"Isi tanpa spasi tepi atau karakter kontrol."))}
 }
 // The account itself is judged by the canonical metadata writer.
 Ok(ValidatedCreditDefault(p))
}
impl<R:crate::business::ports::purchase_policy::SupplierCreditDefaultRepository> PurchasePolicy<R>{
 pub async fn read_credit_default(&self,a:&Actor)->Result<CreditDefault,Failure>{authority::require_company_admin(a,&a.company)?;self.0.read_credit_default(a).await}
 pub async fn apply_credit_default(&self,a:&Actor,p:CreditDefaultCommand)->Result<DefaultReceipt,Failure>{let p=validate_credit_default(a,p)?;self.0.apply_credit_default(a,&p).await}
}

#[cfg(test)]mod defaults443_tests {
 use super::*;
 fn id(s:&str)->Id{Id::parse(s,"id").unwrap()}
 fn actor()->Actor{Actor{id:id("11111111-1111-4111-8111-111111111111"),company:id("22222222-2222-4222-8222-222222222222"),company_admin:true}}
 fn command()->DefaultCommand{DefaultCommand{company_id:actor().company,request_id:id("33333333-3333-4333-8333-333333333333"),kind:DefaultKind::PurchaseDefaults,base_revision:0,advance_account:"1410".into(),payable_account:"2100".into(),reason:"Siapkan pemetaan perusahaan demo".into()}}
 #[test]fn defaults443_requires_genuine_company_admin_scope(){
  let mut a=actor();a.company_admin=false;assert_eq!(validate_defaults(&a,command()).err().unwrap().code,"forbidden");
  let mut p=command();p.company_id=id("44444444-4444-4444-8444-444444444444");assert_eq!(validate_defaults(&actor(),p).err().unwrap().code,"forbidden");
 }
 #[test]fn defaults443_account_pair_revision_and_nonce_are_bounded(){
  assert!(validate_defaults(&actor(),command()).is_ok());
  let mut p=command();p.payable_account=p.advance_account.clone();assert!(validate_defaults(&actor(),p).is_err());
  let mut p=command();p.request_id=actor().id;assert!(validate_defaults(&actor(),p).is_err());
  let mut p=command();p.base_revision=1_000_000;assert!(validate_defaults(&actor(),p).is_err());
  let mut p=command();p.advance_account=" 1410".into();assert!(validate_defaults(&actor(),p).is_err());
 }
 fn credit()->CreditDefaultCommand{CreditDefaultCommand{company_id:actor().company,request_id:command().request_id,kind:CreditDefaultKind::SupplierCreditDefault,base_revision:0,credit_account:"1190".into(),reason:"Akun kredit retur".into()}}
 #[test]fn credit_default_requires_admin_scope_and_bounded_input(){
  assert!(validate_credit_default(&actor(),credit()).is_ok());
  let mut a=actor();a.company_admin=false;assert_eq!(validate_credit_default(&a,credit()).err().unwrap().code,"forbidden");
  let mut p=credit();p.request_id=actor().company;assert!(validate_credit_default(&actor(),p).is_err());
  let mut p=credit();p.base_revision=1_000_000;assert!(validate_credit_default(&actor(),p).is_err());
  for bad in [""," 1190","11\n90"]{let mut p=credit();p.credit_account=bad.into();assert!(validate_credit_default(&actor(),p).is_err());}
 }
 #[cfg(feature="channel")]
 #[test]fn credit_default_wire_is_closed(){
  let value=serde_json::to_value(credit()).unwrap();assert_eq!(value["kind"],"supplier_credit_default");
  assert!(serde_json::from_value::<DefaultCommand>(value.clone()).is_err());
  let mut forged=value;forged["actor_id"]=serde_json::json!(actor().id);assert!(serde_json::from_value::<CreditDefaultCommand>(forged).is_err());
 }
 #[cfg(feature="channel")]
 #[test]fn defaults443_wire_rejects_authority_and_unknown_fields(){
  let value=serde_json::to_value(command()).unwrap();assert_eq!(value["kind"],"purchase_defaults");
  let mut forged=value;forged["actor_id"]=serde_json::json!(actor().id);assert!(serde_json::from_value::<DefaultCommand>(forged).is_err());
 }
}
