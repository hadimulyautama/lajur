#![cfg(feature = "channel")]
// Integration tests for the actual changed read DTO; no mocked replacement DTO.
use app::business::models::advances::{DefaultIssue, Order};
use serde_json::{json, Value};

const COMPANY: &str = "11111111-1111-4111-8111-111111111111";
const ORDER: &str = "22222222-2222-4222-8222-222222222222";
fn legacy() -> Value {
    json!({
        "source": {"document_id":ORDER,"version_id":"33333333-3333-4333-8333-333333333333","revision":1},
        "number":"PO-SYNTHETIC","supplier":{"value":"44444444-4444-4444-8444-444444444444","label":"Synthetic supplier"},
        "date":"2026-12-20","advance_remaining_minor":"200","payable_remaining_minor":"0",
        "detail_path":format!("/pembelian/dokumen/{ORDER}")
    })
}
fn configured() -> Value {
    let mut value=legacy();
    value["purchase_defaults"]=json!({
        "company_id":COMPANY,"revision":1,
        "advance_account":{"value":"P233_DP","label":"Supplier advance"},
        "payable_account":{"value":"P233_AP","label":"Supplier payable"}
    });
    value["purchase_defaults_issue"]=Value::Null;
    value
}
#[test]
fn current_public_order_contract_deserializes_and_roundtrips_defaults() {
    let value=configured();
    let order:Order=serde_json::from_value(value.clone()).expect("actual candidate Order DTO");
    let defaults=order.purchase_defaults.as_ref().expect("mapped defaults");
    assert_eq!(defaults.company_id.as_str(),COMPANY);
    assert_eq!(defaults.revision,1);
    assert_eq!(defaults.advance_account.value,"P233_DP");
    assert_eq!(defaults.payable_account.value,"P233_AP");
    assert!(order.purchase_defaults_issue.is_none());
    let serialized=serde_json::to_value(&order).expect("actual DTO serializes");
    assert_eq!(serialized["purchase_defaults"],value["purchase_defaults"]);
    assert_eq!(serialized["source"],value["source"]);
    assert_eq!(serialized["advance_remaining_minor"],"200");
}
#[test]
fn legacy_and_explicit_setup_required_remain_distinct() {
    let old:Order=serde_json::from_value(legacy()).expect("missing optional fields remain compatible");
    assert!(old.purchase_defaults.is_none());
    assert!(old.purchase_defaults_issue.is_none());
    let mut value=legacy();
    value["purchase_defaults"]=Value::Null;
    value["purchase_defaults_issue"]=json!("setup_required");
    let missing:Order=serde_json::from_value(value).expect("explicit setup state");
    assert!(missing.purchase_defaults.is_none());
    assert_eq!(missing.purchase_defaults_issue,Some(DefaultIssue::SetupRequired));
}
#[test]
fn malformed_or_undeclared_default_shapes_are_rejected() {
    let mut unexpected=configured();
    unexpected["purchase_defaults"]["untrusted_account"]=json!("1200");
    assert!(serde_json::from_value::<Order>(unexpected).is_err());
    let mut wrong_type=configured();
    wrong_type["purchase_defaults"]["revision"]=json!("one");
    assert!(serde_json::from_value::<Order>(wrong_type).is_err());
    let mut wrong_id=configured();
    wrong_id["purchase_defaults"]["company_id"]=json!("not-a-company-id");
    assert!(serde_json::from_value::<Order>(wrong_id).is_err());
    let mut wrong_state=configured();
    wrong_state["purchase_defaults_issue"]=json!("unknown_state");
    assert!(serde_json::from_value::<Order>(wrong_state).is_err());
}
