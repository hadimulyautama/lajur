//! Purchasing document intents. No client-supplied actor, price, tax estimate,
//! ledger balance or journal is accepted as an authoritative source.
use super::{Id, JournalLine};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(rename_all = "snake_case"))]
pub enum Kind {
    Invoice,
    Return,
    Refund,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(rename_all = "snake_case"))]
pub enum Action {
    Create,
    Update,
    Delete,
}

#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Source {
    pub kind: KindSource,
    pub document_id: Id,
    /// Immutable event ID, not a mutable row inferred from a number or label.
    pub version_id: Id,
    pub revision: u32,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(rename_all = "snake_case"))]
pub enum KindSource {
    Receipt,
    Invoice,
    /// Native received-and-invoiced stock purchase26/60. It is not a receipt69.
    DirectInvoice,
    /// Registered invoice65 with immutable unit identities, no inventory effect.
    AssetInvoice,
    Return,
}

#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Item {
    pub order_item_id: Id,
    /// Exact source-unit quantity, at most six decimal places.
    pub quantity: String,
}

#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(
    feature = "channel",
    serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)
)]
pub enum Input {
    Invoice {
        invoice_on: String,
        due_on: Option<String>,
        vendor_number: String,
        payable_account: String,
        reference: String,
        items: Vec<Item>,
    },
    Return {
        returned_on: String,
        vendor_credit_account: String,
        #[cfg_attr(feature="channel",serde(skip_serializing_if="Option::is_none"))]
        gain_account: Option<String>,
        #[cfg_attr(feature="channel",serde(skip_serializing_if="Option::is_none"))]
        credit_confirmed: Option<String>,
        reference: String,
        items: Vec<Item>,
    },
    Refund {
        refunded_on: String,
        cash_account: String,
        amount_minor: String,
        reference: String,
    },
}
impl Input {
    pub fn kind(&self) -> Kind {
        match self {
            Self::Invoice { .. } => Kind::Invoice,
            Self::Return { .. } => Kind::Return,
            Self::Refund { .. } => Kind::Refund,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Command {
    pub company_id: Id,
    pub request_id: Id,
    pub event_id: Id,
    pub document_id: Id,
    pub revision: u32,
    pub kind: Kind,
    pub action: Action,
    pub source: Source,
    pub reason: String,
    pub fingerprint: Option<String>,
    pub input: Option<Input>,
}
#[derive(Clone, Debug)]
pub struct Validated(pub(crate) Command);
impl Validated {
    pub fn command(&self) -> &Command {
        &self.0
    }
}

#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct PreviewItem {
    pub order_item_id: Id,
    pub label: String,
    pub unit: String,
    pub quantity: String,
    pub base_quantity: String,
    pub remaining_after: String,
    /// Inventory carrying value; recoverable input VAT is always separate.
    pub value_minor: String,
    pub input_vat_minor: Option<String>,
    pub credit_minor: Option<String>,
    pub carrying_minor: Option<String>,
    pub accumulated_minor: Option<String>,
    pub gain_minor: Option<String>,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Preview {
    pub fingerprint: String,
    pub items: Vec<PreviewItem>,
    pub total_minor: String,
    pub inventory_minor: Option<String>,
    pub effect_kind: Option<String>,
    pub asset_cost_minor: Option<String>,
    pub accumulated_minor: Option<String>,
    pub carrying_minor: Option<String>,
    pub gain_minor: Option<String>,
    pub input_vat_minor: Option<String>,
    pub journal: Vec<JournalLine>,
    pub message: String,
}
#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Applied {
    pub document_id: Id,
    pub event_id: Id,
    pub revision: u32,
    pub number: String,
    pub replayed: bool,
}
