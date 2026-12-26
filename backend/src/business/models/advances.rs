//! Supplier-advance contracts. Business types contain no HTTP, SQL or ORM.
use super::{Id, purchasing::Action, purchasing::Applied, reads::{Choice, Page}, purchasing_reads::{Availability, Status}};
macro_rules! dto {($name:ident {$($field:ident:$ty:ty),*$(,)?}) => {
 #[derive(Clone,Debug)]
 #[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
 #[cfg_attr(feature="channel",serde(deny_unknown_fields))]
 pub struct $name {$(pub $field:$ty),*}
};}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum Kind {Advance, Allocation}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum AccountKind {Cash,Advance}
impl AccountKind {pub fn as_str(self)->&'static str {match self{Self::Cash=>"cash",Self::Advance=>"advance"}}}
dto!(SourceRef {document_id:Id,version_id:Id,revision:u32});
dto!(Source {order:SourceRef,advance:Option<SourceRef>,invoice:Option<SourceRef>});
dto!(AdvanceInput {date:String,amount_minor:String,cash_account:String,advance_account:String,reference:String});
dto!(AllocationInput {date:String,amount_minor:String,reference:String});
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(untagged))]
pub enum Input {Advance(AdvanceInput),Allocation(AllocationInput)}
impl Input {
 pub fn date(&self)->&str {match self{Self::Advance(v)=>&v.date,Self::Allocation(v)=>&v.date}}
 pub fn amount(&self)->&str {match self{Self::Advance(v)=>&v.amount_minor,Self::Allocation(v)=>&v.amount_minor}}
 pub fn reference(&self)->&str {match self{Self::Advance(v)=>&v.reference,Self::Allocation(v)=>&v.reference}}
}
dto!(Command {company_id:Id,request_id:Id,event_id:Id,document_id:Id,revision:u32,kind:Kind,action:Action,source:Source,reason:String,fingerprint:Option<String>,input:Option<Input>});
#[derive(Clone,Debug)]pub struct Validated(pub(crate)Command);
impl Validated {pub fn command(&self)->&Command{&self.0}}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum CancelledState {Cancelled}
dto!(Cancelled {state:CancelledState,request_id:Id});
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(untagged))]
pub enum Outcome {Applied(Applied),Cancelled(Cancelled)}
dto!(JournalLine {account:String,debit_minor:String,credit_minor:String,leg:String});
dto!(Preview {fingerprint:String,amount_minor:String,advance_before_minor:String,advance_after_minor:String,payable_before_minor:String,payable_after_minor:String,invoice_before_minor:Option<String>,invoice_after_minor:Option<String>,cash_change_minor:String,journal:Vec<JournalLine>,message:String});
dto!(Summary {document_id:Id,event_id:Id,revision:u32,number:String,kind:Kind,status:Status,date:String,amount_minor:String,remaining_minor:String,reference:String,order_id:Id,order_number:String,invoice_id:Option<Id>,invoice_number:Option<String>,detail_path:String});
dto!(Actions {update:Availability,delete:Availability});
dto!(Detail {summary:Summary,command:Command,actions:Actions});
dto!(PurchaseDefaults {company_id:Id,revision:u32,advance_account:Choice,payable_account:Choice});
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum DefaultIssue {SetupRequired,Invalid}
dto!(Order {source:SourceRef,number:String,supplier:Choice,date:String,advance_remaining_minor:String,payable_remaining_minor:String,detail_path:String,purchase_defaults:Option<PurchaseDefaults>,purchase_defaults_issue:Option<DefaultIssue>});
dto!(History {event_id:Id,revision:u32,action:Action,recorded_at:String,actor_label:String,reason:String,journal_ids:Vec<Id>});
dto!(Invoice {document_id:Id,event_id:Id,revision:u32,number:String,date:String,order_id:Id,order_version_id:Id,order_revision:u32,supplier_id:Id,gross_minor:String,paid_minor:String,allocated_minor:String,remaining_minor:String,allocation_history:String,payment_history:String,payable_account:String});
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum ReadKind{Order,Documents,Detail,History,Accounts,Invoices,Invoice,Request}
impl ReadKind{pub fn as_str(self)->&'static str{match self{Self::Order=>"order",Self::Documents=>"documents",Self::Detail=>"detail",Self::History=>"history",Self::Accounts=>"accounts",Self::Invoices=>"invoices",Self::Invoice=>"invoice",Self::Request=>"request"}}}
#[derive(Clone,Debug)]
pub struct ReadQuery {pub company:Id,pub kind:ReadKind,pub id:Option<Id>,pub order_id:Option<Id>,pub document_kind:Option<Kind>,pub account_kind:Option<AccountKind>,pub q:String,pub page:u32,pub per_page:u32}
#[derive(Clone,Debug)]pub struct ValidatedRead(pub(crate)ReadQuery);
impl ValidatedRead{pub fn query(&self)->&ReadQuery{&self.0}}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize))]
#[cfg_attr(feature="channel",serde(untagged))]
pub enum ReadReply {Order(Order),Documents(Page<Summary>),Detail(Detail),History(Page<History>),Accounts(Page<Choice>),Invoices(Page<Invoice>),Invoice(Invoice),Request(Outcome)}
