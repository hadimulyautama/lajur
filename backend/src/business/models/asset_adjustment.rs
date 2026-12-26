//! Typed intent and curated replies. Canonical62 owns all financial calculations.
use super::Id;
use std::collections::BTreeMap;
pub type Input=BTreeMap<String,String>;
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct PreviewRequest{pub company_id:Id,pub acquisition_id:Id,pub input:Input}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Command{pub company_id:Id,pub asset_id:Id,pub request_id:Id,pub input:Input,pub fingerprint:String}
#[derive(Clone,Debug)]pub struct Validated(pub(crate) Command);
impl Validated{pub fn command(&self)->&Command{&self.0}}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Component{pub id:Id,pub name:String,pub cost_minor:String,pub accumulated_minor:String,pub residual_minor:String,pub months:Option<u32>,pub start:Option<String>,pub stop:Option<String>}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Book{pub company_id:Id,pub acquisition_id:Id,pub asset_id:Id,pub name:String,pub mode:String,pub revision:u32,pub cost_minor:String,pub accumulated_minor:String,pub book_minor:String,pub verified:bool,pub components:Vec<Component>}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Source{pub value:String,pub label:String,pub available_minor:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Account{pub code:String,pub label:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Options{pub sources:Vec<Source>,pub loss_accounts:Vec<Account>}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct PreviewComponent{pub id:Id,pub name:String,pub book_minor:String,pub depreciation_label:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Line{pub account:String,pub debit_minor:String,pub credit_minor:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Preview{pub fingerprint:String,pub book_after_minor:String,pub components:Vec<PreviewComponent>,pub lines:Vec<Line>,pub source_note:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Applied{pub company_id:Id,pub asset_id:Id,pub request_id:Id,pub receipt_id:Id}

#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Choice{pub value:String,pub label:String,pub description:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct ChoicePage{pub items:Vec<Choice>,pub page:u32,pub more:bool,pub limit_reached:bool}

/// One recorded adjustment. Stored bindings, fingerprints and identities stay private.
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct Created{pub name:String,pub cost_minor:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct HistorySource{pub document_id:Id,pub number:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct HistoryItem{pub revision:u32,pub current:bool,pub kind:String,pub effective:String,pub recorded_at:String,pub reason:String,pub reference:String,pub start:Option<String>,pub component:Option<String>,pub created:Vec<Created>,pub used_minor:Option<String>,pub source:Option<HistorySource>,pub journal:Option<String>,pub book_before_minor:String,pub book_after_minor:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct HistoryPagination{pub page:u32,pub per_page:u32,pub total:u32,pub more:bool}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
pub struct History{pub company_id:Id,pub acquisition_id:Id,pub asset_id:Id,pub items:Vec<HistoryItem>,pub pagination:HistoryPagination}
