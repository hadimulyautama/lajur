//! Cash and bank balances and movements. Reading them never posts or reconciles.
use super::Id;

#[derive(Clone, Debug)]
pub struct CashQuery {
    pub company: Id,
    pub q: String,
    pub page: u32,
    pub per_page: u32,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct CashAccount {
    pub code: String,
    pub name: String,
    pub active: bool,
    pub balance_minor: String,
    /// Bank evidence can be matched for this account.
    pub reconcilable: bool,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct CashMovement {
    pub journal_id: Id,
    /// A transfer between two accounts has two lines in one journal.
    pub line: u32,
    pub date: String,
    pub description: String,
    pub account_code: String,
    pub account_name: String,
    pub in_minor: String,
    pub out_minor: String,
    /// Absent while bank reconciliation is not installed.
    pub reconciliation: Option<String>,
}
