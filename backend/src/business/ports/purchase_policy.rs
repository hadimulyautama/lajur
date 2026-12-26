use crate::business::{models::{Actor,Id,purchase_policy::{State,Receipt,Status,Validated}},ports::Operation};
pub trait PurchasePolicyRepository:Send+Sync {
 fn read<'a>(&'a self,actor:&'a Actor)->Operation<'a,State>;
 fn apply<'a>(&'a self,actor:&'a Actor,p:&'a Validated)->Operation<'a,Receipt>;
 fn status<'a>(&'a self,actor:&'a Actor,key:&'a Id)->Operation<'a,Status>;
}

pub trait SupplierCreditDefaultRepository:Send+Sync {
 fn read_credit_default<'a>(&'a self,actor:&'a Actor)->Operation<'a,crate::business::models::purchase_policy::CreditDefault>;
 fn apply_credit_default<'a>(&'a self,actor:&'a Actor,p:&'a crate::business::models::purchase_policy::ValidatedCreditDefault)->Operation<'a,crate::business::models::purchase_policy::DefaultReceipt>;
}
pub trait PurchaseDefaultsRepository:Send+Sync {
 fn apply_defaults<'a>(&'a self,actor:&'a Actor,p:&'a crate::business::models::purchase_policy::ValidatedDefaults)->Operation<'a,crate::business::models::purchase_policy::DefaultReceipt>;
}
