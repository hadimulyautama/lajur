//! Closed read intents. No client-supplied tenant/actor, arbitrary RPC name,
//! SQL filter or pagination outside the agreed 10/20/50/100 contract.
use super::{Actor, Failure, Id, purchasing::Kind};
use super::{
    purchasing::{Applied, Input, KindSource},
    reads::{Choice, ChoicePage, Page, PageInfo},
};
use crate::business::services::input::text;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ReadKind {
    Sources,
    Source,
    Choices,
    Documents,
    Document,
    History,
    Payments,
    Request,
}
impl ReadKind {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Sources => "sources",
            Self::Source => "source",
            Self::Choices => "choices",
            Self::Documents => "documents",
            Self::Document => "document",
            Self::History => "history",
            Self::Payments => "payments",
            Self::Request => "request",
        }
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AccountKind {
    Payable,
    VendorCredit,
    AssetGain,
    Cash,
}
impl AccountKind {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Payable => "payable_account",
            Self::VendorCredit => "vendor_credit_account",
            Self::AssetGain => "asset_gain_account",
            Self::Cash => "cash_account",
        }
    }
}
#[derive(Clone, Debug)]
pub struct ReadQuery {
    pub company: Id,
    pub kind: ReadKind,
    pub id: Option<Id>,
    /// Target operation: invoice selects receipts; return selects invoices;
    /// refund selects returns. Never infer a source type from a document number.
    pub document_kind: Option<Kind>,
    pub account_kind: Option<AccountKind>,
    pub selected: Option<String>,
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

macro_rules! dto {
    ($name:ident {$($field:ident:$ty:ty),* $(,)?}) => {
        #[derive(Clone,Debug)]
        #[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
        #[cfg_attr(feature="channel",serde(deny_unknown_fields))]
        pub struct $name { $(pub $field:$ty),* }
    }
}
dto!(SourceSummary {
    kind:KindSource,document_id:Id,version_id:Id,revision:u32,number:String,
    supplier:Choice,source_on:String,available_minor:String,can_create:bool,hold_reason:Option<String>
});
#[derive(Clone, Debug)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum SourceTaxTreatment { Masukan, Persediaan, Aset }
dto!(SourceTax { treatment:SourceTaxTreatment,label:String,rate:String,net_minor:String,vat_minor:String,gross_minor:String,reference:String });
dto!(SourceAsset {asset_id:Id,ordinal:u32,serial:Option<String>,location:Option<String>});
dto!(SourceItem {
    order_item_id: Id,
    label: String,
    unit: String,
    base_unit: String,
    quantity: String,
    remaining: String,
    value_minor: String,
    tax: Option<SourceTax>,
    asset: Option<SourceAsset>
});
dto!(Source {
    kind:KindSource,document_id:Id,version_id:Id,revision:u32,number:String,supplier:Choice,
    source_on:String,available_minor:String,can_create:bool,hold_reason:Option<String>,
    warehouse:Option<Choice>,received_on:Option<String>,recognized_on:String,items:Vec<SourceItem>
});
dto!(Stored {
    document_id: Id,
    event_id: Id,
    revision: u32,
    number: String,
    kind: Kind,
    source: Source,
    input: Input
});
#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(rename_all = "snake_case"))]
pub enum Status {
    Active,
    Deleted,
    Replaced,
}
#[derive(Clone, Debug, PartialEq, Eq)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(rename_all = "snake_case"))]
pub enum Origin {
    Direct,
    Receipt,
    Asset,
}
dto!(SourceRef {kind:KindSource,document_id:Id});
dto!(Summary {
    document_id: Id,
    event_id: Id,
    revision: u32,
    number: String,
    kind: Kind,
    status: Status,
    date: String,
    supplier: Choice,
    source_number: String,
    total_minor: String,
    remaining_minor: String,
    origin: Origin,
    detail_path: String,
    // Only the list names it, and only for a return or refund.
    source: Option<SourceRef>
});
dto!(Availability {allowed:bool,reason:Option<String>});
dto!(Actions {
    update: Availability,
    delete: Availability,
    duplicate: Availability,
    create_return: Availability,
    refund: Availability,
    pay: Availability
});
dto!(HistoryEntry {event_id:Id,revision:u32,action:super::purchasing::Action,actor_id:Id,actor_label:String,recorded_at:String,reason:String,journal_ids:Vec<Id>,stock_document_ids:Vec<Id>});
dto!(Detail {summary:Summary,document:Stored,actions:Actions,history:Vec<HistoryEntry>,history_page:PageInfo});
#[derive(Clone,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum PaymentKind {Payment,Reversal}
dto!(PaymentParent {document_id:Id,number:String,detail_path:String});
#[derive(Clone,Debug,PartialEq,Eq)]
#[cfg_attr(feature="channel",derive(serde::Serialize,serde::Deserialize))]
#[cfg_attr(feature="channel",serde(rename_all="snake_case"))]
pub enum SinglePaymentStatus {Active,Corrected,Deleted}
dto!(SinglePaymentActions {document_id:Id,revision:u32,detail_path:String,status:SinglePaymentStatus,can_update:bool,can_delete:bool,hold_reason:Option<String>});
dto!(PaymentEntry {id:Id,source_id:Option<Id>,kind:PaymentKind,date:String,amount_minor:String,cash:Choice,journal_id:Id,reference:String,actor_label:String,can_delete:bool,hold_reason:Option<String>,parent:Option<PaymentParent>,recorded_at:Option<String>,single:Option<SinglePaymentActions>});
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize))]
#[cfg_attr(feature = "channel", serde(untagged))]
pub enum ReadReply {
    Sources(Page<SourceSummary>),
    Source(Source),
    Choices(ChoicePage),
    Documents(Page<Summary>),
    Document(Detail),
    History(Page<HistoryEntry>),
    Payments(Page<PaymentEntry>),
    Request(Applied),
}

pub fn validate(actor: &Actor, query: ReadQuery) -> Result<ValidatedRead, Failure> {
    crate::business::services::authority::require_company_admin(actor, &query.company)?;
    if query.page == 0 || query.page > 10_000 || ![10, 20, 50, 100].contains(&query.per_page) {
        return Err(Failure::invalid(
            "page",
            "Pilih halaman dan jumlah tampil yang sah.",
        ));
    }
    text(&query.q, 160, false, "q")?;
    let needs_id = matches!(
        query.kind,
        ReadKind::Source | ReadKind::Document | ReadKind::History | ReadKind::Payments | ReadKind::Request
    );
    if needs_id != query.id.is_some() {
        return Err(Failure::invalid(
            "id",
            "Identitas dokumen tidak sesuai operasi baca.",
        ));
    }
    let needs_kind = matches!(
        query.kind,
        ReadKind::Sources | ReadKind::Source | ReadKind::Documents
    );
    if needs_kind != query.document_kind.is_some() {
        return Err(Failure::invalid(
            "kind",
            "Jenis dokumen tidak sesuai operasi baca.",
        ));
    }
    if (query.kind == ReadKind::Choices) != query.account_kind.is_some() {
        return Err(Failure::invalid(
            "account_kind",
            "Jenis pilihan akun tidak sesuai.",
        ));
    }
    if query.kind != ReadKind::Choices && query.selected.is_some() {
        return Err(Failure::invalid(
            "selected",
            "Pilihan akun tidak tersedia pada operasi ini.",
        ));
    }
    if let Some(selected) = &query.selected {
        text(selected, 64, true, "selected")?;
    }
    if !matches!(
        query.kind,
        ReadKind::Choices | ReadKind::Sources | ReadKind::Documents
    ) && !query.q.is_empty()
    {
        return Err(Failure::invalid(
            "q",
            "Pencarian tidak tersedia pada operasi ini.",
        ));
    }
    if matches!(
        query.kind,
        ReadKind::Source | ReadKind::Document | ReadKind::Request
    ) && (query.page != 1 || query.per_page != 20)
    {
        return Err(Failure::invalid(
            "page",
            "Detail tunggal tidak menerima halaman tambahan.",
        ));
    }
    Ok(ValidatedRead(query))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[cfg(feature = "channel")]
    #[test]
    fn observed_synthetic_sql_responses_match_closed_read_dtos() {
        let sample: serde_json::Value = serde_json::from_str(include_str!(
            "../../../tests/fixtures/purchasing-read-v1.json"
        ))
        .unwrap();
        for name in ["documents_invoice", "documents_return", "documents_refund"] {
            serde_json::from_value::<Page<Summary>>(sample[name].clone()).unwrap();
        }
        let mut named = sample["documents_return"].clone();
        named["items"][0]["source"] = serde_json::json!({"kind":"asset_invoice","document_id":"00000000-0000-4000-8000-000000000001"});
        let named: Page<Summary> = serde_json::from_value(named).unwrap();
        assert!(matches!(named.items[0].source.as_ref().unwrap().kind, KindSource::AssetInvoice));
        serde_json::from_value::<Source>(sample["source"].clone()).unwrap();
        serde_json::from_value::<Page<PaymentEntry>>(sample["payments"].clone()).unwrap();
        for name in ["paid_invoice", "return", "refund"] {
            serde_json::from_value::<Detail>(sample[name].clone()).unwrap();
        }
    }
    #[cfg(feature = "channel")]
    #[test]
    fn read_dto_rejects_undocumented_columns_instead_of_forwarding_them() {
        let sample: serde_json::Value = serde_json::from_str(include_str!(
            "../../../tests/fixtures/purchasing-read-v1.json"
        ))
        .unwrap();
        let mut source = sample["source"].clone();
        source["internal_actor_oid"] = serde_json::json!(1234);
        assert!(serde_json::from_value::<Source>(source).is_err());
        let mut detail = sample["paid_invoice"].clone();
        detail["document"]["source"]["supplier"]["private_note"] = serde_json::json!("hidden");
        assert!(serde_json::from_value::<Detail>(detail).is_err());
    }
    #[cfg(feature="channel")]
    #[test]
    fn observed_asset_facade_decodes_without_fictitious_warehouse_or_arrival() {
        let sample: serde_json::Value = serde_json::from_str(include_str!("../../../tests/fixtures/purchasing-asset-source74.json")).unwrap();
        let source: Source = serde_json::from_value(sample["source_initial"].clone()).unwrap();
        assert!(matches!(source.kind, KindSource::AssetInvoice));
        assert!(source.warehouse.is_none() && source.received_on.is_none());
        let mixed: Source = serde_json::from_value(sample["mixed_tax_source"].clone()).unwrap();
        assert!(mixed.items.iter().any(|item| item.tax.as_ref().is_some_and(|tax| matches!(tax.treatment, SourceTaxTreatment::Aset))));
        let identified: Source = serde_json::from_value(sample["source_with_asset_identity"].clone()).unwrap();
        assert!(identified.items.iter().all(|item| item.asset.as_ref().is_some_and(|asset| asset.ordinal > 0)));
        for name in ["return_a_preview","refund_a_preview","return_b_correction_preview"] { serde_json::from_value::<super::super::purchasing::Preview>(sample[name].clone()).unwrap(); }
        for name in ["return_a_detail","deleted_return_detail"] { serde_json::from_value::<Detail>(sample[name].clone()).unwrap(); }
    }
    fn id(n: u8) -> Id {
        Id::parse(&format!("00000000-0000-4000-8000-{n:012}"), "id").unwrap()
    }
    fn actor() -> Actor {
        Actor {
            id: id(1),
            company: id(2),
            company_admin: true,
        }
    }
    fn list() -> ReadQuery {
        ReadQuery {
            company: id(2),
            kind: ReadKind::Documents,
            id: None,
            document_kind: Some(Kind::Invoice),
            account_kind: None,
            selected: None,
            q: String::new(),
            page: 1,
            per_page: 20,
        }
    }
    #[test]
    fn tenant_and_role_checked_before_reader() {
        let mut q = list();
        q.company = id(3);
        assert_eq!(validate(&actor(), q).unwrap_err().code, "forbidden");
        let mut a = actor();
        a.company_admin = false;
        assert!(validate(&a, list()).is_err());
    }
    #[test]
    fn only_supported_server_page_sizes_and_bounds() {
        for n in [10, 20, 50, 100] {
            let mut q = list();
            q.per_page = n;
            assert!(validate(&actor(), q).is_ok());
        }
        for n in [0, 1, 21, 101, 1000] {
            let mut q = list();
            q.per_page = n;
            assert!(validate(&actor(), q).is_err());
        }
        for n in [0, 10001] {
            let mut q = list();
            q.page = n;
            assert!(validate(&actor(), q).is_err());
        }
    }
    #[test]
    fn source_type_is_explicit_for_each_target_action() {
        for kind in [Kind::Invoice, Kind::Return, Kind::Refund] {
            let mut q = list();
            q.kind = ReadKind::Sources;
            q.document_kind = Some(kind);
            assert!(validate(&actor(), q).is_ok());
        }
        let mut q = list();
        q.document_kind = None;
        assert!(validate(&actor(), q).is_err());
    }
    #[test]
    fn detail_requires_one_id_and_no_foreign_filters() {
        let mut q = list();
        q.kind = ReadKind::Document;
        q.document_kind = None;
        assert!(validate(&actor(), q.clone()).is_err());
        q.id = Some(id(3));
        assert!(validate(&actor(), q.clone()).is_ok());
        q.q = "other".into();
        assert!(validate(&actor(), q.clone()).is_err());
        q.q.clear();
        q.page = 2;
        assert!(validate(&actor(), q).is_err());
    }
    #[test]
    fn choices_cannot_select_document_or_arbitrary_account_role() {
        let mut q = list();
        q.kind = ReadKind::Choices;
        q.document_kind = None;
        q.account_kind = Some(AccountKind::Payable);
        q.selected = Some("2100".into());
        assert!(validate(&actor(), q.clone()).is_ok());
        q.account_kind = None;
        assert!(validate(&actor(), q).is_err());
        let mut q = list();
        q.selected = Some("2100".into());
        assert!(validate(&actor(), q).is_err());
    }
    #[test]
    fn unknown_ack_lookup_is_closed_read_not_a_repost() {
        let mut q = list();
        q.kind = ReadKind::Request;
        q.document_kind = None;
        q.id = Some(id(3));
        assert!(validate(&actor(), q.clone()).is_ok());
        q.document_kind = Some(Kind::Invoice);
        assert!(validate(&actor(), q).is_err());
    }
    #[test]
    fn search_is_bounded_and_cannot_smuggle_control_characters() {
        for s in ["a".repeat(161), "a\nb".into()] {
            let mut q = list();
            q.q = s;
            assert!(validate(&actor(), q).is_err());
        }
    }
}

#[cfg(all(test,feature="channel"))]
mod payment_history486 {
 use super::*;
 use serde_json::{json,Value};
 fn entry()->Value {json!({
 "id":"11111111-1111-4111-8111-111111111111","source_id":null,"kind":"payment","date":"2026-12-25",
 "amount_minor":"600","cash":{"value":"1110","label":"Kas demo"},"journal_id":"22222222-2222-4222-8222-222222222222",
 "reference":"SYNTHETIC-486","actor_label":"demo@contoh.invalid","can_delete":true,"hold_reason":null,
 "parent":null,"recorded_at":"2026-12-25T02:19:16.000000Z",
 "single":{"document_id":"11111111-1111-4111-8111-111111111111","revision":1,
 "detail_path":"/pembelian/penyelesaian/uangsupplier/dokumen/11111111-1111-4111-8111-111111111111",
 "status":"active","can_update":true,"can_delete":true,"hold_reason":null}})}
 #[test]
 fn canonical_single_history_retains_actions_and_stays_closed(){
  for status in ["active","corrected","deleted"]{
   let mut row=entry();row["single"]["status"]=json!(status);
   let parsed:PaymentEntry=serde_json::from_value(row.clone()).unwrap();
   assert_eq!(serde_json::to_value(parsed).unwrap(),row);
  }
  let mut legacy=entry();legacy.as_object_mut().unwrap().remove("single");
  assert!(serde_json::from_value::<PaymentEntry>(legacy).unwrap().single.is_none());
  let mut reversal=entry();reversal["kind"]=json!("reversal");reversal["single"]=Value::Null;
  assert!(serde_json::from_value::<PaymentEntry>(reversal).unwrap().single.is_none());
  let mut unknown=entry();unknown["single"]["untrusted_capability"]=json!(true);
  assert!(serde_json::from_value::<PaymentEntry>(unknown).is_err());
  let mut unknown_status=entry();unknown_status["single"]["status"]=json!("approved");
  assert!(serde_json::from_value::<PaymentEntry>(unknown_status).is_err());
  let mut malformed=entry();malformed["single"]["document_id"]=json!("not-an-id");
  assert!(serde_json::from_value::<PaymentEntry>(malformed).is_err());
  let mut root_extra=entry();root_extra["secret"]=json!("not-accepted");
  assert!(serde_json::from_value::<PaymentEntry>(root_extra).is_err());
 }
}
