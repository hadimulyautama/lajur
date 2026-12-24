//! PRIVATE candidate: direct Goods commands use the SAME canonical supplier71 writer.
//! Module registration/controller/serde build are pending; no HTTP claim.
use super::{Id, JournalLine, purchasing::Action, reads::Choice, supplier_money::{CashEffect, InvoiceEffect}};
macro_rules! dto {($name:ident {$($field:ident:$ty:ty),*$(,)?}) => {
    #[derive(Clone,Debug)]
    #[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
    #[cfg_attr(feature="channel",serde(deny_unknown_fields))]
    pub struct $name {$(pub $field:$ty),*}
};}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum Kind { DirectGoodsAdvance, DirectGoodsAllocation }
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum InvoiceScope { DirectGoods }
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum AdvanceScope { DirectGoodsAdvance }
dto!(PaidAdvanceVersion { document_id:Id, version_id:Id, revision:u32 });
dto!(DirectInvoiceVersion { scope:InvoiceScope, document_id:Id, version_id:Id, revision:u32 });
dto!(AdvanceInput { supplier_id:Id, date:String, amount_minor:String, cash_account:String, reference:String, default_revision:u32 });
dto!(AllocationInput { advance:PaidAdvanceVersion, invoice:DirectInvoiceVersion, date:String, amount_minor:String, reference:String });
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(untagged))]
pub enum Input { Advance(AdvanceInput), Allocation(AllocationInput) }
impl Input {
    pub fn date(&self)->&str {match self {Self::Advance(v)=>&v.date,Self::Allocation(v)=>&v.date}}
    pub fn amount(&self)->&str {match self {Self::Advance(v)=>&v.amount_minor,Self::Allocation(v)=>&v.amount_minor}}
    pub fn reference(&self)->&str {match self {Self::Advance(v)=>&v.reference,Self::Allocation(v)=>&v.reference}}
}
dto!(Command { company_id:Id, request_id:Id, event_id:Id, document_id:Id, revision:u32, kind:Kind, action:Action, reason:String, fingerprint:Option<String>, input:Input });
#[derive(Clone,Debug)]
pub struct Validated(pub(crate) Command);
impl Validated {pub fn command(&self)->&Command {&self.0}}
dto!(AdvanceSource { scope:AdvanceScope, document_id:Id, version_id:Id, revision:u32 });
dto!(AdvanceEffect { source:AdvanceSource, number:String, before_minor:String, after_minor:String });
dto!(Preview { fingerprint:String, kind:Kind, action:Action, date:String, supplier:Choice, amount_minor:String,
    cash_change_minor:String, cash_effects:Vec<CashEffect>, advance_effects:Vec<AdvanceEffect>,
    invoice_effects:Vec<InvoiceEffect>, journal:Vec<JournalLine>, reversal_journal:Vec<JournalLine>, message:String });

// Read-only source contracts384. No raw account/remaining balance is accepted in commands.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum LabelOrigin { SourceSnapshot, CurrentCompanyMaster }
dto!(PaidAdvance {
    source:AdvanceSource, number:String, date:String, supplier:Choice,
    amount_minor:String, allocated_minor:String, remaining_minor:String,
    advance_account:Choice, source_path:String, label_origin:LabelOrigin
});
// Reuse the already-published G1 default projection; no duplicate account policy.
pub type CompanyDefaults=super::advances::PurchaseDefaults;
pub type DefaultIssue=super::advances::DefaultIssue;
dto!(Defaults { purchase_defaults:Option<CompanyDefaults>, purchase_defaults_issue:Option<DefaultIssue> });
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum ReadKind { PaidAdvances, Defaults }
impl ReadKind {
    pub fn as_str(self)->&'static str {match self {
        Self::PaidAdvances=>"direct_goods_advances77",Self::Defaults=>"purchase_defaults77"
    }}
}
#[derive(Clone,Debug)]
pub struct ReadQuery {pub company:Id,pub kind:ReadKind,pub supplier:Option<Id>,pub q:String,pub page:u32,pub per_page:u32}
#[derive(Clone,Debug)]
pub struct ValidatedRead(pub(crate) ReadQuery);
impl ValidatedRead {pub fn query(&self)->&ReadQuery{&self.0}}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize))]
#[cfg_attr(feature="channel",serde(untagged))]
pub enum ReadReply { PaidAdvances(super::reads::Page<PaidAdvance>), Defaults(Defaults) }

#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum SourceKind { PaidAdvance, Invoice }
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(untagged))]
pub enum SourceIdentity { PaidAdvance(AdvanceSource), Invoice(DirectInvoiceVersion) }
dto!(SourceReference { kind:SourceKind, source:SourceIdentity, number:String, source_path:String, amount_minor:String });
dto!(Detail {
    summary:super::supplier_money::Summary,
    input:Input,
    actions:super::supplier_money::Actions,
    cash_account:Option<Choice>,
    cash_label_origin:Option<LabelOrigin>,
    sources:Vec<SourceReference>
});
