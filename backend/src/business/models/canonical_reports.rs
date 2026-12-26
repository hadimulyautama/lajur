//! Bounded, curated report DTOs; monetary units are canonical decimal strings.
use super::Id;
#[derive(Clone,Debug)]pub struct Query{pub company:Id,pub kind:String,pub from:String,pub to:String,pub q:String,pub page:u32,pub per_page:u32}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Account{pub code:String,pub name:String,pub category:String,pub active:bool,pub amount_minor:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Balance{pub assets_minor:String,pub liabilities_minor:String,pub equity_accounts_minor:String,pub result_accounts_minor:String,pub debit_minor:String,pub credit_minor:String,pub line_count:u64,pub total:u64,pub rows:Vec<Account>}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Group{pub category:String,pub debit_minor:String,pub credit_minor:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Movement{pub journal_id:Id,pub date:String,pub number:String,pub category:String,pub reason:String,pub debit_minor:String,pub credit_minor:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Cash{pub opening_minor:String,pub closing_minor:String,pub observed_debit_minor:String,pub observed_credit_minor:String,pub groups:Vec<Group>,pub total:u64,pub unmapped_journals:u64,pub rows:Vec<Movement>}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Snapshot{pub company_id:Id,pub from:String,pub requested_to:String,pub cutoff:String,pub server_business_day:String,pub timezone:String,pub kind:String,pub q:String,pub page:u32,pub per_page:u32,pub journal_count:u64,pub invalid_journal_count:u64,pub cash_root_present:bool,pub balance:Balance,pub cash:Cash,pub snapshot_fingerprint:String}
#[derive(Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize))]
pub struct Report{pub snapshot:Snapshot,pub equity_total_minor:String,pub balance_difference_minor:String,pub cash_difference_minor:String,pub cash_classification_complete:bool,pub limitations:Vec<&'static str>}
