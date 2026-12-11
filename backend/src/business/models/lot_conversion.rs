//! Physical-lot selection is separate from canonical FIFO/AVERAGE valuation.
//! Unknown operational cost is None, never a fabricated zero.
use super::{Id, JournalLine, purchasing::{Action, Applied}, advances::Outcome,
    reads::{Choice, Page}, purchasing_reads::{Availability, HistoryEntry, Status}};
macro_rules! dto {($name:ident {$($field:ident:$ty:ty),*$(,)?}) => {
    #[derive(Clone,Debug)]
    #[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
    #[cfg_attr(feature="channel",serde(deny_unknown_fields))]
    pub struct $name {$(pub $field:$ty),*}
};}
dto!(Output {quantity:String,unit:String});
dto!(LotAllocation {lot_id:Id,revision:u32,quantity_base:String});
dto!(Material {product_id:Id,unit:String,quantity:String,lots:Vec<LotAllocation>});
dto!(ProcessCost {account:String,amount_minor:String});
dto!(Byproduct {product_id:Id,unit:String,quantity:String,book_value_minor:String});
dto!(SideValue {product_id:Id,amount_minor:String});
dto!(OperationalAllocation {basis:String,side_values:Vec<SideValue>});
dto!(Input {warehouse_id:Id,date:String,manufactured_product_id:Id,formula_revision:u32,
    reference:String,output:Output,materials:Vec<Material>,process_costs:Vec<ProcessCost>,
    byproducts:Vec<Byproduct>,book_allocation_basis:String,
    operational_allocation:Option<OperationalAllocation>});
dto!(Command {company_id:Id,request_id:Id,event_id:Id,document_id:Id,revision:u32,
    action:Action,reason:String,fingerprint:Option<String>,input:Option<Input>});
#[derive(Clone,Debug)] pub struct Validated(pub(crate) Command);
impl Validated {pub fn command(&self)->&Command {&self.0}}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="UPPERCASE"))]
pub enum BookMethod {Fifo,Average}
dto!(Policy {id:Id,revision:u32,method:BookMethod});
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum OriginKind {Incoming,Conversion,Unidentified}
dto!(LotOrigin {kind:OriginKind,document_id:Option<Id>,number:Option<String>,
    document_date:Option<String>,stock_recognized_on:Option<String>,
    detail_path:Option<String>,supplier_batch:Option<String>});
// operational_cost_minor is the TOTAL cost still available in the lot,
// never a unit price or canonical book value. Unknown remains None.
dto!(Lot {lot_id:Id,revision:u32,product:Choice,warehouse:Choice,label:String,
    base_unit:String,available_quantity_base:String,operational_cost_minor:Option<String>,
    origin:LotOrigin,origin_quantity_base:String,origin_operational_cost_minor:Option<String>});
dto!(LotSnapshot {lot_id:Id,revision:u32,label:String,quantity_base:String,
    available_before_quantity_base:String,available_after_quantity_base:String,
    operational_cost_minor:Option<String>});
dto!(MaterialSnapshot {ordinal:u32,product:Choice,unit:String,quantity:String,
    base_unit:String,quantity_base:String,ratio_source:String,ratio_base:String,
    lots:Vec<LotSnapshot>,operational_cost_minor:Option<String>,book_value_minor:Option<String>});
dto!(OutputSnapshot {product:Choice,unit:String,quantity:String,base_unit:String,
    quantity_base:String,book_value_minor:String,operational_cost_minor:Option<String>});
dto!(Blocker {field:String,code:String,message:String});
dto!(Preview {fingerprint:String,action:Action,date:String,warehouse:Choice,policy:Policy,
    materials:Vec<MaterialSnapshot>,outputs:Vec<OutputSnapshot>,
    material_book_value_minor:String,process_cost_minor:String,book_total_minor:String,
    operational_cost_minor:Option<String>,difference_minor:Option<String>,journal:Vec<JournalLine>,
    reversal_journal:Vec<JournalLine>,blockers:Vec<Blocker>,message:String});
// Reference quantities can be absent in existing actual-input formula mode.
// These readonly ratios are server snapshots, never accepted in command input.
dto!(ReferenceOutput {quantity:Option<String>,unit:String});
dto!(FormulaMaterial {product:Choice,unit:String,quantity:Option<String>,
    base_unit:String,ratio_source:String,ratio_base:String});
dto!(Formula {product:Choice,revision:u32,output:ReferenceOutput,materials:Vec<FormulaMaterial>,byproducts:Vec<FormulaMaterial>});
dto!(Summary {document_id:Id,event_id:Id,revision:u32,number:String,date:String,
    warehouse:Choice,product:Choice,quantity:String,unit:String,status:Status,
    reference:String,detail_path:String});
dto!(Actions {update:Availability,delete:Availability});
// Current server-verified lot revision/capacity per original material ordinal.
// Correction excludes active input consumption, never the same event's output.
// If unavailable, update is disabled explicitly and these rows stay empty.
dto!(Detail {summary:Summary,input:Input,preview:Preview,actions:Actions,editor_lots:Vec<Vec<Lot>>});
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum ReadKind {Lots,Warehouses,Products,Accounts,Formulas,Formula,Documents,Detail,History,Request}
impl ReadKind {pub fn as_str(self)->&'static str {match self {
    Self::Lots=>"lots",Self::Warehouses=>"warehouses",Self::Products=>"products",Self::Accounts=>"accounts",Self::Formulas=>"formulas",
    Self::Formula=>"formula",Self::Documents=>"documents",Self::Detail=>"detail",
    Self::History=>"history",Self::Request=>"request"}}}
#[derive(Clone,Debug)]
pub struct ReadQuery {pub company:Id,pub kind:ReadKind,pub id:Option<Id>,
    pub document_revision:Option<u32>,pub warehouse_id:Option<Id>,pub product_id:Option<Id>,pub q:String,pub page:u32,pub per_page:u32}
#[derive(Clone,Debug)] pub struct ValidatedRead(pub(crate) ReadQuery);
impl ValidatedRead {pub fn query(&self)->&ReadQuery {&self.0}}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize))]
#[cfg_attr(feature="channel",serde(untagged))]
pub enum ReadReply {Lots(Page<Lot>),Warehouses(Page<Choice>),Products(Page<Choice>),Accounts(Page<Choice>),Formulas(Page<Choice>),
    Formula(Formula),Documents(Page<Summary>),Detail(Detail),History(Page<HistoryEntry>),Request(Outcome)}
// Applied remains the shared canonical receipt shape; no separate lot-side commit.
pub type AppliedConversion = Applied;

// Add-only dated read. No command capacity, cost or unit ratio supplied by client.
#[derive(Clone,Debug)]
pub struct AvailabilityQuery {pub company:Id,pub warehouse:Id,pub date:String,
    pub formula:Id,pub formula_revision:u32,pub product:Option<Id>,pub q:String,pub page:u32,pub per_page:u32}
#[derive(Clone,Debug)]pub struct ValidatedAvailability(pub(crate) AvailabilityQuery);
impl ValidatedAvailability {pub fn query(&self)->&AvailabilityQuery{&self.0}}
dto!(AvailabilityContext {company_id:Id,warehouse_id:Id,date:String,manufactured_product_id:Id,formula_revision:u32});
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum MaterialReadiness {Ready,Blocked}
dto!(MaterialAvailability {ordinal:u32,product_id:Id,unit:String,base_unit:String,
    ratio_source:String,ratio_base:String,available_quantity_base:Option<String>,state:MaterialReadiness,reason:Option<String>});
dto!(AvailabilitySnapshot {context:AvailabilityContext,checked_at:String,fingerprint:String,materials:Vec<MaterialAvailability>});
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize))]
#[cfg_attr(feature="channel",serde(untagged))]
pub enum AvailabilityReply {Summary(AvailabilitySnapshot),Lots(Page<Lot>)}
