//! App intent for the existing canonical77 unbilled asset receipt writer.
//! Never accepts a price, journal, actor, fake invoice or depreciation instruction.
use super::Id;
#[derive(Clone,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum Kind{AssetReceiptRecognition}
#[derive(Clone,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct AccountBinding{pub line_id:Id,pub asset_account:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Command{
 pub kind:Kind,pub company_id:Id,pub request_id:Id,pub document_id:Id,pub receipt_id:Id,
 pub document_revision:u32,pub receipt_revision:u32,pub defaults_revision:u32,
 pub recognized_on:String,pub unbilled_account:String,pub accounts:Vec<AccountBinding>,
 pub reference:String,pub fingerprint:Option<String>,
}
#[derive(Clone,Debug)]pub struct Validated(pub(crate) Command);
impl Validated{pub fn command(&self)->&Command{&self.0}}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Line{pub id:Id,pub label:String,pub quantity:String,pub unit:String,pub estimate_minor:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Context{pub company_id:Id,pub document_id:Id,pub number:String,pub supplier:String,
 pub document_revision:u32,pub receipt_id:Id,pub receipt_revision:u32,pub controlled_on:String,
 pub defaults_revision:u32,pub advance_account:String,pub payable_account:String,
 pub recognized:bool,pub invoiced:bool,pub lines:Vec<Line>}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct JournalLine{pub account:String,pub debit_minor:String,pub credit_minor:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Applied{pub company_id:Id,pub document_id:Id,pub receipt_id:Id,pub request_id:Id}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Preview{pub company_id:Id,pub document_id:Id,pub receipt_id:Id,pub fingerprint:String,
 pub recognized_on:String,pub total_minor:String,pub asset_count:u32,pub journal:Vec<JournalLine>}

#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Choice{pub value:String,pub label:String}
#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Choices{pub items:Vec<Choice>,pub page:u32,pub more:bool}
