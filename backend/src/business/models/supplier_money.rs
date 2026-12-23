//! Supplier money intents; the canonical repository owns all source balances and posting.
use super::{Id, purchasing::Action};
macro_rules! dto {($name:ident {$($field:ident:$ty:ty),*$(,)?}) => {
    #[derive(Clone,Debug)]
    #[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
    #[cfg_attr(feature="channel",serde(deny_unknown_fields))]
    pub struct $name {$(pub $field:$ty),*}
};}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(rename_all = "snake_case"))]
pub enum Kind {
    AdvanceRefund,
    BatchPayment,
    /// Existing receipt27 only: no create and exactly one original invoice.
    SinglePayment,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(rename_all = "snake_case"))]
pub enum AdvanceScope {
    GoodsOrder,
    AssetPurchase,
    LegacyAcquisition,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(rename_all = "snake_case"))]
pub enum InvoiceScope {
    DirectGoods,
    ReceiptInvoice,
    AssetPurchase,
}
// The DP financial event is immutable. Its owner is never inferred from a name.
dto!(AdvanceSource {
    scope: AdvanceScope,
    owner_document_id: Id,
    advance_event_id: Id
});
dto!(InvoiceSource {
    scope: InvoiceScope,
    document_id: Id,
    version_id: Id,
    revision: u32
});
dto!(RefundInput {
    source: AdvanceSource,
    date: String,
    amount_minor: String,
    cash_account: String,
    reference: String
});
dto!(PaymentAllocation {
    source: InvoiceSource,
    amount_minor: String
});
dto!(PaymentInput {supplier_id:Id, date:String, amount_minor:String, cash_account:String, reference:String, allocations:Vec<PaymentAllocation>});
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(untagged))]
pub enum Input {
    Refund(RefundInput),
    Payment(PaymentInput),
}
impl Input {
    pub fn date(&self) -> &str {
        match self {
            Self::Refund(v) => &v.date,
            Self::Payment(v) => &v.date,
        }
    }
    pub fn amount(&self) -> &str {
        match self {
            Self::Refund(v) => &v.amount_minor,
            Self::Payment(v) => &v.amount_minor,
        }
    }
    pub fn cash(&self) -> &str {
        match self {
            Self::Refund(v) => &v.cash_account,
            Self::Payment(v) => &v.cash_account,
        }
    }
    pub fn reference(&self) -> &str {
        match self {
            Self::Refund(v) => &v.reference,
            Self::Payment(v) => &v.reference,
        }
    }
}
dto!(Command {company_id:Id, request_id:Id, event_id:Id, document_id:Id, revision:u32, kind:Kind, action:Action, reason:String, fingerprint:Option<String>, input:Option<Input>});
#[derive(Clone, Debug)]
pub struct Validated(pub(crate) Command);
impl Validated {
    pub fn command(&self) -> &Command {
        &self.0
    }
}

// Responses contain verified facts, never client-provided balances.
use super::{
    JournalLine,
    purchasing_reads::{Availability, HistoryEntry, Status},
    reads::{Choice, Page},
};
dto!(CashEffect {
    account: Choice,
    change_minor: String
});
dto!(AdvanceEffect {
    source: AdvanceSource,
    number: String,
    before_minor: String,
    after_minor: String
});
dto!(InvoiceEffect {
    source: InvoiceSource,
    number: String,
    account: Choice,
    before_minor: String,
    after_minor: String,
    applied_before_minor: String,
    applied_after_minor: String
});
dto!(Preview {fingerprint:String,kind:Kind,action:Action,date:String,supplier:Choice,amount_minor:String,cash_change_minor:String,cash_effects:Vec<CashEffect>,advance_effects:Vec<AdvanceEffect>,invoice_effects:Vec<InvoiceEffect>,journal:Vec<JournalLine>,reversal_journal:Vec<JournalLine>,message:String});
dto!(Advance {
    source: AdvanceSource,
    number: String,
    date: String,
    supplier: Choice,
    amount_minor: String,
    allocated_minor: String,
    refunded_minor: String,
    remaining_minor: String,
    advance_account: Choice,
    source_path: String
});
dto!(Invoice {
    source: InvoiceSource,
    number: String,
    date: String,
    supplier: Choice,
    gross_minor: String,
    paid_minor: String,
    allocated_minor: String,
    remaining_minor: String,
    payable_account: Choice,
    source_path: String
});

#[derive(Clone,Copy,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum SummaryKind {
    AdvanceRefund, BatchPayment, SinglePayment,
    DirectGoodsAdvance, DirectGoodsAllocation,
}

dto!(Summary {
    document_id: Id,
    event_id: Id,
    revision: u32,
    number: String,
    kind: SummaryKind,
    status: Status,
    date: String,
    supplier: Choice,
    supplier_label_origin: Option<super::direct_goods_money::LabelOrigin>,
    amount_minor: String,
    reference: String,
    detail_path: String
});
dto!(Actions {
    update: Availability,
    delete: Availability
});
// Even a deleted document retains its last financial input for audit. It is
// separate from Command, whose Delete must never accept replacement input.
dto!(SourceReference {number:String,source_path:String,amount_minor:String});
dto!(Detail {
    sources: Vec<SourceReference>,
    cash_account: Choice,
    summary: Summary,
    input: Input,
    actions: Actions
});

#[derive(Clone,Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(untagged))]
pub enum MoneyDetail {
    Legacy(Detail),
    Direct(super::direct_goods_money::Detail),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ReadKind {
    Advances,
    Invoices,
    Suppliers,
    Accounts,
    Documents,
    Detail,
    History,
    Request,
}
impl ReadKind {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Advances => "advances",
            Self::Invoices => "invoices",
            Self::Suppliers => "suppliers",
            Self::Accounts => "accounts",
            Self::Documents => "documents",
            Self::Detail => "detail",
            Self::History => "history",
            Self::Request => "request",
        }
    }
}
#[derive(Clone, Debug)]
pub struct ReadQuery {
    pub company: Id,
    pub kind: ReadKind,
    pub id: Option<Id>,
    pub supplier: Option<Id>,
    pub document_kind: Option<Kind>,
    pub q: String,
    pub page: u32,
    pub per_page: u32,
}
#[derive(Clone, Debug)]
pub struct ValidatedRead(pub(crate) ReadQuery);
impl ValidatedRead {
    pub fn query(&self) -> &ReadQuery {
        &self.0
    }
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize))]
#[cfg_attr(feature = "channel", serde(untagged))]
pub enum ReadReply {
    Advances(Page<Advance>),
    Invoices(Page<Invoice>),
    Suppliers(Page<Choice>),
    Accounts(Page<Choice>),
    Documents(Page<Summary>),
    Detail(MoneyDetail),
    History(Page<HistoryEntry>),
    Request(super::advances::Outcome),
}
