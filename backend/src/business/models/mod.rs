use std::fmt;

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Failure {
    pub code: &'static str,
    pub field: String,
    pub message: &'static str,
}
impl Failure {
    pub fn invalid(field: impl Into<String>, message: &'static str) -> Self {
        Self {
            code: "validation",
            field: field.into(),
            message,
        }
    }
    pub fn forbidden() -> Self {
        Self {
            code: "forbidden",
            field: String::new(),
            message: "Akses perusahaan tidak tersedia.",
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(try_from = "String", into = "String"))]
pub struct Id(String);
impl Id {
    pub fn parse(value: &str, field: &str) -> Result<Self, Failure> {
        let valid = value.len() == 36
            && value.bytes().enumerate().all(|(i, b)| {
                if [8, 13, 18, 23].contains(&i) {
                    b == b'-'
                } else {
                    b.is_ascii_digit() || (b'a'..=b'f').contains(&b)
                }
            })
            && value != "00000000-0000-0000-0000-000000000000";
        if !valid {
            return Err(Failure::invalid(field, "Identitas dokumen tidak sah."));
        }
        Ok(Self(value.to_owned()))
    }
    pub fn as_str(&self) -> &str {
        &self.0
    }
}
impl fmt::Display for Id {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

#[derive(Clone, Debug)]
pub struct Actor {
    pub id: Id,
    pub company: Id,
    pub company_admin: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(rename_all = "snake_case"))]
pub enum Action {
    Receive,
    Update,
    Recognize,
    Delete,
}
impl Action {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Receive => "receive",
            Self::Update => "update",
            Self::Recognize => "recognize",
            Self::Delete => "delete",
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct ReceiptItem {
    #[cfg_attr(feature = "channel", serde(rename = "order_item_id"))]
    pub order_item: Id,
    pub quantity: String,
}
#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct VerifiedCost {
    #[cfg_attr(feature = "channel", serde(rename = "order_item_id"))]
    pub order_item: Id,
    /// Integer minor currency units per source PO unit; never per-base-unit rounding.
    pub unit_cost_minor: String,
}
#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Recognition {
    pub control_on: String,
    pub grni_account: String,
    pub evidence: String,
    pub costs: Vec<VerifiedCost>,
}
#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct ReceiptInput {
    #[cfg_attr(feature = "channel", serde(rename = "warehouse_id"))]
    pub warehouse: Id,
    pub received_on: String,
    pub delivery_number: String,
    pub reference: String,
    pub items: Vec<ReceiptItem>,
    /// None means physical receipt only. Unknown cost is not a zero cost.
    pub recognition: Option<Recognition>,
}
#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Command {
    #[cfg_attr(feature = "channel", serde(rename = "company_id"))]
    pub company: Id,
    #[cfg_attr(feature = "channel", serde(rename = "request_id"))]
    pub request: Id,
    #[cfg_attr(feature = "channel", serde(rename = "event_id"))]
    pub event: Id,
    #[cfg_attr(feature = "channel", serde(rename = "receipt_id"))]
    pub receipt: Id,
    pub revision: u32,
    #[cfg_attr(feature = "channel", serde(rename = "order_id"))]
    pub order: Id,
    pub order_revision: u32,
    pub action: Action,
    pub reason: String,
    pub input: Option<ReceiptInput>,
    pub fingerprint: Option<String>,
}
#[derive(Clone, Debug)]
pub struct ValidatedCommand(pub(crate) Command);
impl ValidatedCommand {
    pub fn command(&self) -> &Command {
        &self.0
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Applied {
    #[cfg_attr(feature = "channel", serde(rename = "receipt_id"))]
    pub receipt: Id,
    #[cfg_attr(feature = "channel", serde(rename = "event_id"))]
    pub event: Id,
    pub revision: u32,
    pub number: String,
    pub replayed: bool,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct PreviewItem {
    #[cfg_attr(feature = "channel", serde(rename = "order_item_id"))]
    pub order_item: Id,
    #[cfg_attr(feature = "channel", serde(rename = "product_id"))]
    pub product: Id,
    pub label: String,
    pub source_unit: String,
    pub base_unit: String,
    pub quantity: String,
    pub base_quantity: String,
    pub remaining_after: String,
    pub recognized_before: String,
    /// None is unknown/not recognized; Some("0") is a proven rounded-zero amount.
    pub value_minor: Option<String>,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct JournalLine {
    pub account: String,
    pub label: String,
    pub debit_minor: String,
    pub credit_minor: String,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Preview {
    pub fingerprint: String,
    pub items: Vec<PreviewItem>,
    pub total_minor: Option<String>,
    pub journal: Vec<JournalLine>,
    pub message: String,
}

impl TryFrom<String> for Id {
    type Error = Failure;
    fn try_from(value: String) -> Result<Self, Self::Error> {
        Self::parse(&value, "identity")
    }
}
impl From<Id> for String {
    fn from(value: Id) -> Self {
        value.0
    }
}
impl fmt::Display for Failure {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(self.message)
    }
}
pub mod reads;
pub mod purchasing;
pub mod purchasing_reads;

pub mod advances;
pub mod supplier_money;
pub mod lot_conversion;

pub mod financial_document;
pub mod sales_returns;

pub mod closing_preview;

pub mod period_control;

pub mod asset_adjustment;

pub mod canonical_reports;

pub mod purchase_documents;
pub mod asset_register;
pub mod cash_bank;
pub mod expenses;
pub mod sales_documents;

pub mod direct_goods_money;

pub mod purchase_policy;

pub mod asset_receipt;
