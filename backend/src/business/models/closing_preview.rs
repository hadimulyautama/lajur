use super::Id;
#[derive(Clone,Debug)]
pub struct Query { pub company:Id,pub period:String,pub page:u32,pub account_page:u32,pub per_page:u32 }
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Account {pub code:String,pub name:String,pub category:String,pub opening_minor:String,pub debit_minor:String,pub credit_minor:String,pub ending_minor:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Obligation {pub company_id:Id,pub module:String,pub document_id:Id,pub version:u32,pub ordinal:u32,pub book_date:String,pub label:String,pub last_kind:Option<String>,pub reason:String,pub journal_id:Option<Id>,pub journal_valid:bool,pub amount_minor:Option<String>,pub expected_minor:Option<String>,pub attempted_at:Option<String>}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Snapshot {
 pub company_id:Id,pub from:String,pub to:String,pub cutoff:String,pub server_business_day:String,pub page:u32,pub account_page:u32,pub per_page:u32,
 pub journal_count:u64,pub invalid_journal_count:u64,pub total_accounts:u64,pub total_outstanding:u64,pub inactive_plan_count:u64,
 pub opening_minor:String,pub debit_minor:String,pub credit_minor:String,pub ending_minor:String,pub accounts:Vec<Account>,pub outstanding:Vec<Obligation>,pub snapshot_fingerprint:String,
}
#[derive(Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize))]
pub struct Classification {pub operational_verified:u64,pub structural_verified:u64,pub unresolved:u64,pub revision:Option<String>,pub state:&'static str}
#[derive(Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize))]
pub struct Preview {pub snapshot:Snapshot,pub classification:Classification,pub closing_available:bool,pub assessment:&'static str,pub timezone:&'static str,pub limitations:Vec<&'static str>}
