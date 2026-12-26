use super::{Applied, Id, ReceiptInput};
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Choice {
    pub value: String,
    pub label: String,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct PageInfo {
    pub page: u32,
    pub per_page: u32,
    pub more: bool,
    /// Absent only where the source cannot count a filtered list cheaply.
    pub total: Option<u64>,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Page<T> {
    pub items: Vec<T>,
    pub pagination: PageInfo,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Snapshot<T> {
    pub company_id: Id,
    pub documents: Page<T>,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct OrderSummary {
    pub id: Id,
    pub revision: u32,
    pub number: String,
    pub date: String,
    pub supplier: Choice,
    pub status: String,
    pub can_receive: bool,
    pub hold_reason: Option<String>,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct OrderItem {
    pub id: Id,
    pub product_id: Id,
    pub label: String,
    pub source_unit: String,
    pub base_unit: String,
    pub ratio_source: String,
    pub ratio_base: String,
    pub ordered: String,
    pub received: String,
    pub recognized: String,
    pub remaining: String,
    /// As agreed on the order, per source unit; it verifies no cost by itself.
    pub order_price_minor: Option<String>,
    pub tax_mode: Option<String>,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Order {
    pub summary: OrderSummary,
    pub items: Vec<OrderItem>,
}
#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(rename_all = "snake_case"))]
pub enum ReceiptStatus {
    PhysicalOnly,
    Recognized,
    Deleted,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct ReceiptSummary {
    pub id: Id,
    pub event_id: Id,
    pub revision: u32,
    pub number: String,
    pub order_id: Id,
    pub order_number: String,
    pub supplier: Choice,
    pub warehouse: Choice,
    pub received_on: String,
    pub control_on: Option<String>,
    pub status: ReceiptStatus,
    pub total_minor: Option<String>,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Actions {
    pub update: bool,
    pub delete: bool,
    pub recognize: bool,
    pub hold_reason: Option<String>,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct HistoryEntry {
    pub event_id: Id,
    pub revision: u32,
    pub action: String,
    pub actor_id: Id,
    pub actor_label: String,
    pub recorded_at: String,
    pub reason: String,
    pub journal_ids: Vec<Id>,
    pub stock_document_ids: Vec<Id>,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Receipt {
    pub summary: ReceiptSummary,
    pub input: ReceiptInput,
    pub actions: Actions,
    pub history: Vec<HistoryEntry>,
    pub history_page: PageInfo,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct ChoicePage {
    pub items: Vec<Choice>,
    pub page: u32,
    pub more: bool,
    pub selected_extra: Option<Choice>,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ReadKind {
    Orders,
    Order,
    Choices,
    Receipts,
    Receipt,
    History,
    Request,
}
impl ReadKind {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Orders => "orders",
            Self::Order => "order",
            Self::Choices => "choices",
            Self::Receipts => "receipts",
            Self::Receipt => "receipt",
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
    pub order: Option<Id>,
    pub q: String,
    pub page: u32,
    pub per_page: u32,
    pub choice_kind: Option<String>,
    pub selected: Option<String>,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize))]
#[cfg_attr(feature = "channel", serde(untagged))]
pub enum ReadReply {
    Orders(Page<OrderSummary>),
    Order(Order),
    Choices(ChoicePage),
    Receipts(Page<ReceiptSummary>),
    Receipt(Receipt),
    History(Page<HistoryEntry>),
    Request(Applied),
}


#[cfg(all(test, feature = "channel"))]
mod status_tests {
    use super::ReceiptStatus;
    #[test]
    fn receipt_status_is_exact_openapi_enum() {
        for (raw, expected) in [("physical_only", ReceiptStatus::PhysicalOnly), ("recognized", ReceiptStatus::Recognized), ("deleted", ReceiptStatus::Deleted)] {
            let encoded = serde_json::to_string(raw).unwrap();
            assert_eq!(serde_json::from_str::<ReceiptStatus>(&encoded).unwrap(), expected);
            assert_eq!(serde_json::to_string(&expected).unwrap(), encoded);
        }
        for raw in ["fisik", "diakui", "dihapus", "unknown"] {
            assert!(serde_json::from_value::<ReceiptStatus>(serde_json::json!(raw)).is_err());
        }
    }
}
