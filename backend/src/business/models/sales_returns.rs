//! Shipment-return intent and read contracts, independent of the HTTP/database.
//! Canonical47/50 validates money, physical provenance and fiscal effects. No
//! product, price, cost, actor, journal or balance is accepted from the client.
use super::{Id, JournalLine, financial_document::DocumentAction, reads::{Choice, Page}};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum SourceKind { UnbilledDelivery }

#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct SourceRef {
    pub kind: SourceKind,
    pub document_id: Id,
    pub version_id: Id,
    pub revision: u32,
}
#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Item {
    pub source_id: Id,
    pub quantity: String,
    pub destination_warehouse_id: Id,
}
#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct FiscalEvidence {
    pub reference: String,
    pub document_on: String,
    pub confirmed: bool,
}
#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Input {
    pub returned_on: String,
    /// One actual46 delivery version contains one physical order item. Multi-
    /// delivery consolidation is a separate contract, never implicit merging.
    pub items: Vec<Item>,
    pub fiscal_evidence: Option<FiscalEvidence>,
}
#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Command {
    pub company_id: Id,
    pub request_id: Id,
    pub document_id: Id,
    pub revision: u32,
    pub action: DocumentAction,
    pub source: SourceRef,
    pub reason: String,
    pub fingerprint: Option<String>,
    /// Delete carries the stored input shown in confirmation. Native50 compares
    /// it to the original and rejects modified source/quantity/date fields.
    pub input: Input,
}
#[derive(Clone, Debug)]
pub struct Validated(pub(crate) Command);
impl Validated { pub fn command(&self)->&Command { &self.0 } }

#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Totals {
    pub quantity: String,
    pub net_minor: String,
    pub vat_minor: String,
    pub gross_minor: String,
    pub inventory_minor: String,
    pub unbilled_minor: String,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum JournalKind { Inverse, Replacement }
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct JournalLeg { pub kind: JournalKind, pub lines: Vec<JournalLine> }
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Preview {
    pub fingerprint: String,
    pub before: Totals,
    pub after: Totals,
    pub delta: Totals,
    pub remaining_after: String,
    pub unit: String,
    pub journal: Vec<JournalLeg>,
    pub message: String,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Applied {
    pub request_id: Id,
    pub document_id: Id,
    /// Assigned by the canonical writer, not invented in the browser.
    pub event_id: Id,
    pub revision: u32,
    pub number: String,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum Origin { Invoice, UnbilledDelivery }
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum Status { Active, Deleted }
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Summary {
    pub document_id: Id,
    pub event_id: Id,
    pub revision: u32,
    pub number: String,
    pub date: String,
    pub customer: Choice,
    pub total_minor: String,
    pub status: Status,
    pub origin: Origin,
    pub source_number: String,
    /// Closed relative path emitted by the server; legacy invoice-return detail
    /// remains available while the new shipment UI is added incrementally.
    pub detail_path: String,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct SourceSummary {
    pub source: SourceRef,
    pub number: String,
    pub date: String,
    pub customer: Choice,
    pub quantity_available: String,
    pub unit: String,
    pub available_minor: String,
    pub can_create: bool,
    pub hold_reason: Option<String>,
}
/// Immutable source identity for historical detail. Current capacity is a
/// separate optional read: an invalidated current version is not zero stock.
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct SourceIdentity {
    pub source: SourceRef,
    pub number: String,
    pub date: String,
    pub customer: Choice,
    pub unit: String,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct CurrentCapacity {
    pub quantity_available: String,
    pub available_minor: String,
    pub can_create: bool,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct SourceItem {
    pub source_id: Id,
    pub label: String,
    pub unit: String,
    pub base_unit: String,
    pub delivered_quantity: String,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Source {
    pub summary: SourceIdentity,
    pub current_capacity: Option<CurrentCapacity>,
    pub hold_reason: Option<String>,
    pub warehouse: Choice,
    pub item: SourceItem,
    pub vat_minor: String,
    pub fiscal_evidence_required: bool,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Guard { pub allowed: bool, pub reason: Option<String> }
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Actions { pub update: Guard, pub delete: Guard, pub duplicate: Guard }
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Stored {
    pub summary: Summary,
    pub source: SourceRef,
    pub input: Input,
    pub destination_warehouse: Choice,
    pub reason: String,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct Detail { pub document: Stored, pub source: Source, pub actions: Actions }
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct JournalRef { pub id: Id, pub number: String, pub kind: String }
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(deny_unknown_fields))]
pub struct History {
    pub event_id: Id,
    pub revision: u32,
    pub action: DocumentAction,
    pub date: String,
    pub recorded_at: String,
    pub actor: Choice,
    pub reason: String,
    pub journal: Vec<JournalRef>,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ReadKind { Documents, Sources, Source, Document, History, Choices }
#[derive(Clone, Debug)]
pub struct ReadQuery {
    pub company: Id,
    pub kind: ReadKind,
    pub id: Option<Id>,
    pub excluding_document: Option<Id>,
    pub selected: Option<Id>,
    pub q: String,
    pub status: Option<Status>,
    pub page: u32,
    pub per_page: u32,
}
#[derive(Clone, Debug)]
pub struct ValidatedRead(pub(crate) ReadQuery);
impl ValidatedRead { pub fn query(&self)->&ReadQuery { &self.0 } }
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(untagged))]
pub enum ReadReply {
    Documents(Page<Summary>), Sources(Page<SourceSummary>), Source(Source),
    Document(Detail), History(Page<History>), Choices(Page<Choice>),
}
