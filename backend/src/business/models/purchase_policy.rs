//! Company policy metadata; no financial document or journal is manufactured.
use super::Id;
macro_rules! dto {($name:ident {$($f:ident:$t:ty),*$(,)?})=>{
 #[derive(Clone,Debug)]
 #[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
 #[cfg_attr(feature="channel",serde(deny_unknown_fields))]
 pub struct $name {$(pub $f:$t),*}
};}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub enum Kind { #[cfg_attr(feature="channel",serde(rename="purchase_policy"))] PurchasePolicy }
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub enum AppliesTo { #[cfg_attr(feature="channel",serde(rename="new_purchases_and_postings"))] NewPurchasesAndPostings }
dto!(State {company_id:Id,revision:u32,order_required:bool,can_edit:bool,applies_to:AppliesTo});
dto!(Command {company_id:Id,request_id:Id,kind:Kind,base_revision:u32,order_required:bool,reason:String});
dto!(Receipt {company_id:Id,request_id:Id,committed_revision:u32,replayed:bool,revision:u32,order_required:bool,can_edit:bool,applies_to:AppliesTo});
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(tag="status",rename_all="snake_case",deny_unknown_fields))]
pub enum Status { NotFound {policy:State}, Committed {receipt:Receipt} }
pub struct Validated(pub(crate) Command);
impl Validated {pub fn command(&self)->&Command{&self.0}}

#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub enum DefaultKind { #[cfg_attr(feature="channel",serde(rename="purchase_defaults"))] PurchaseDefaults }
dto!(DefaultCommand {company_id:Id,request_id:Id,kind:DefaultKind,base_revision:u32,advance_account:String,payable_account:String,reason:String});
dto!(DefaultReceipt {company_id:Id,request_id:Id,revision:u32});
// Optional company default for the supplier credit account of a purchase return.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub enum CreditDefaultKind { #[cfg_attr(feature="channel",serde(rename="supplier_credit_default"))] SupplierCreditDefault }
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum CreditIssue {SetupRequired,Inactive,Invalid}
dto!(CreditDefault {company_id:Id,revision:u32,account:Option<super::reads::Choice>,valid:bool,issue:Option<CreditIssue>});
dto!(CreditDefaultCommand {company_id:Id,request_id:Id,kind:CreditDefaultKind,base_revision:u32,credit_account:String,reason:String});
pub struct ValidatedCreditDefault(pub(crate) CreditDefaultCommand);
impl ValidatedCreditDefault {pub fn command(&self)->&CreditDefaultCommand{&self.0}}
pub struct ValidatedDefaults(pub(crate) DefaultCommand);
impl ValidatedDefaults {pub fn command(&self)->&DefaultCommand{&self.0}}
