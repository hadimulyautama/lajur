//! Real Laravel middleware/controller pipeline, no socket or DB connection.
//! The explicit cfg(test) no-connect configuration prevents network/DB use.
use super::*;
use base64::{Engine, engine::general_purpose::URL_SAFE_NO_PAD};
use hmac::{Hmac, Mac};
use laravel::testing::MakesHttpRequests;
use serde_json::{Value, json};
use sha2::{Digest, Sha256};
use std::{
    path::PathBuf,
    sync::atomic::{AtomicU64, Ordering},
    time::{SystemTime, UNIX_EPOCH},
};
const PREFIX: &str = "/api/v1/purchasing/receiving";
const BOOT: &str = "1234567890abcdef1234567890abcdef";
static NONCE: AtomicU64 = AtomicU64::new(1);
fn application() -> laravel::Application {
    // This file is deliberately not a CA. No test is permitted to connect;
    // the cfg(test) no-connect configuration rejects before connect/credential use.
    let config = Database::from_values(
        "lajur-fixture.railway.internal".into(),
        "lajur_http_fixture".into(),
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/internal-v1.json"),
        r#"{"lajur_test_actor":"public-test-only"}"#.into(),
        false,
    )
    .unwrap();
    let verifier = Arc::new(Verifier::new(std::array::from_fn(|i| i as u8), BOOT.into()).unwrap());
    configure(config, verifier)
        .replace_env(laravel::config::Env::default())
        .create()
}
fn hash(value: &[u8]) -> String {
    Sha256::digest(value)
        .iter()
        .map(|b| format!("{b:02x}"))
        .collect()
}
fn signed(method: &str, target: &str, body: &[u8]) -> String {
    let vector: Value =
        serde_json::from_str(include_str!("../../tests/fixtures/internal-v1.json")).unwrap();
    let mut c = vector["envelope"].clone();
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_millis() as i64;
    c["iat_ms"] = json!(now);
    c["exp_ms"] = json!(now + 15000);
    let n = NONCE.fetch_add(1, Ordering::Relaxed) as u128;
    c["nonce"] = json!(URL_SAFE_NO_PAD.encode(n.to_be_bytes()));
    c["method"] = json!(method);
    c["target_sha256"] = json!(hash(target.as_bytes()));
    c["body_sha256"] = json!(hash(body));
    c["content_type"] = json!(if method == "POST" {
        "application/json"
    } else {
        ""
    });
    let payload = URL_SAFE_NO_PAD.encode(serde_json::to_vec(&c).unwrap());
    let mut mac =
        Hmac::<Sha256>::new_from_slice(&std::array::from_fn::<_, 32, _>(|i| i as u8)).unwrap();
    mac.update(b"lajur-internal/v1.");
    mac.update(payload.as_bytes());
    format!(
        "LajurInternal v1.{payload}.{}",
        URL_SAFE_NO_PAD.encode(mac.finalize().into_bytes())
    )
}
#[tokio::test]
async fn health_boots_without_db_or_internal_auth_but_api_does_not() {
    let app = application();
    app.get("/up").await.assert_ok();
    let r = app
        .get(format!("{PREFIX}/orders"))
        .header("x-actor", "11111111-1111-4111-8111-111111111111")
        .await;
    r.assert_status(403);
    assert_eq!(r.json()["code"], "forbidden");
    assert_eq!(r.header("cache-control"), Some("no-store"));
}
#[tokio::test]
async fn valid_signed_route_reaches_no_connect_test_configuration() {
    let app = application();
    let path = format!("{PREFIX}/orders?q=%2B&page=1");
    let token = signed("GET", &path, b"");
    let r = app.get(&path).header("authorization", token).await;
    r.assert_status(503);
    assert_eq!(r.json()["code"], "unavailable");
    assert_eq!(r.header("cache-control"), Some("no-store"));
}
#[tokio::test]
async fn query_validation_rejects_duplicate_unknown_and_invalid_page_size() {
    let app = application();
    for query in ["page=1&page=2", "actor_id=forged", "per_page=15"] {
        let path = format!("{PREFIX}/orders?{query}");
        let r = app
            .get(&path)
            .header("authorization", signed("GET", &path, b""))
            .await;
        r.assert_status(422);
        assert_eq!(r.json()["code"], "validation");
    }
}
#[tokio::test]
async fn encoded_target_tampering_is_rejected_before_controller() {
    let app = application();
    let signed_path = format!("{PREFIX}/orders?q=%2B");
    let r = app
        .get(format!("{PREFIX}/orders?q=+"))
        .header("authorization", signed("GET", &signed_path, b""))
        .await;
    r.assert_status(403);
    assert_eq!(r.json()["code"], "forbidden");
}
#[tokio::test]
async fn a_valid_internal_nonce_cannot_dispatch_twice() {
    let app = application();
    let path = format!("{PREFIX}/orders");
    let token = signed("GET", &path, b"");
    app.get(&path)
        .header("authorization", &token)
        .await
        .assert_status(503);
    app.get(&path)
        .header("authorization", &token)
        .await
        .assert_status(403);
}
#[tokio::test]
async fn bound_body_and_dto_do_not_accept_an_authority_override() {
    let app = application();
    let path = format!("{PREFIX}/preview");
    let body = serde_json::to_vec(
        &json!({"actor_id":"forged","company_id":"22222222-2222-4222-8222-222222222222"}),
    )
    .unwrap();
    let r = app
        .post(&path)
        .header("authorization", signed("POST", &path, &body))
        .header("content-type", "application/json")
        .body(body)
        .await;
    r.assert_status(422);
    assert_eq!(r.json()["code"], "validation");
}
#[tokio::test]
async fn signed_oversize_body_is_bounded_before_controller() {
    let app = application();
    let path = format!("{PREFIX}/preview");
    let body = vec![b' '; crate::presentation::middleware::internal::BODY_LIMIT + 1];
    let r = app
        .post(&path)
        .header("authorization", signed("POST", &path, &body))
        .header("content-type", "application/json")
        .body(body)
        .await;
    r.assert_status(413);
    assert_eq!(r.json()["code"], "validation");
}

#[test]
fn business_day_changes_at_wib_midnight_not_utc_midnight() {
    let date = time::Date::from_calendar_date(2026, time::Month::December, 8).unwrap();
    let before = date.with_hms(16, 59, 59).unwrap().assume_utc();
    let after = date.with_hms(17, 0, 0).unwrap().assume_utc();
    assert_eq!(
        business_day_at(before),
        Day::parse("2026-12-08", "today").unwrap()
    );
    assert_eq!(
        business_day_at(after),
        Day::parse("2026-12-09", "today").unwrap()
    );
}

#[tokio::test]
async fn supplier_money_signed_routes_are_registered_and_fail_closed_before_database() {
    let app=application();
    let prefix="/api/v1/purchasing/supplier-money";
    for suffix in ["/accounts","/suppliers","/documents"] {
        let target=format!("{prefix}{suffix}");let token=signed("GET",&target,b"");
        let reply=app.get(target).header("authorization",token).await;
        reply.assert_status(503);assert_eq!(reply.json()["code"],"unavailable");
    }
    let target=format!("{prefix}/commands");
    let reply=app.post(target).json(&json!({})).await;
    reply.assert_status(403);assert_eq!(reply.json()["code"],"forbidden");
}

#[tokio::test]
async fn sales_return_route_is_signed_and_stays_closed_without_the_full_package_seal() {
    let app=application();
    let path="/api/v1/sales/returns/documents?per_page=20";
    app.get(path).await.assert_status(403);
    let r=app.get(path).header("authorization",signed("GET",path,b"")).await;
    r.assert_status(503);
    assert_eq!(r.json()["code"],"unavailable");
    assert!(r.json()["message"].as_str().unwrap().starts_with("Retur Pengiriman"));
}
#[tokio::test]
async fn sales_return_http_rejects_client_money_and_actor_without_database_use() {
    let app=application();
    let path="/api/v1/sales/returns/preview";
    let mut value=json!({
      "company_id":"11111111-1111-4111-8111-111111111111",
      "request_id":"33333333-3333-4333-8333-333333333333",
      "document_id":"44444444-4444-4444-8444-444444444444",
      "revision":0,"action":"create",
      "source":{"kind":"unbilled_delivery","document_id":"55555555-5555-4555-8555-555555555555","version_id":"66666666-6666-4666-8666-666666666666","revision":1},
      "reason":"Barang kembali","input":{"returned_on":"2026-12-10","items":[{"source_id":"77777777-7777-4777-8777-777777777777","quantity":"4","destination_warehouse_id":"88888888-8888-4888-8888-888888888888"}],"fiscal_evidence":null}
    });
    for key in ["amount_minor","actor_id","event_id"] {
        value[key]=json!("arbitrary");
        let body=serde_json::to_vec(&value).unwrap();
        let r=app.post(path).header("authorization",signed("POST",path,&body)).header("content-type","application/json").body(body).await;
        r.assert_status(422);assert_eq!(r.json()["code"],"validation");
        value.as_object_mut().unwrap().remove(key);
    }
}

#[tokio::test]
async fn purchase_documents_route_is_signed_read_only_and_fails_closed() {
    let app = application();
    let path = "/api/v1/purchasing/documents?kind=penawaran&status=semua&per_page=20";
    app.get(path).await.assert_status(403);
    let reply = app.get(path).header("authorization", signed("GET", path, b"")).await;
    reply.assert_status(503);
    assert!(reply.json()["message"].as_str().unwrap().starts_with("Daftar Penawaran"));
    for expenses in ["documents?status=belum", "schedules?status=aktif", "prepaid", "payees"] {
        let path = format!("/api/v1/expenses/{expenses}");
        app.get(&path).await.assert_status(403);
        let reply = app.get(&path).header("authorization", signed("GET", &path, b"")).await;
        reply.assert_status(503);
        assert!(reply.json()["message"].as_str().unwrap().starts_with("Daftar Biaya"));
    }
    for cash in ["accounts", "movements?q=kas"] {
        let path = format!("/api/v1/cash-bank/{cash}");
        app.get(&path).await.assert_status(403);
        let reply = app.get(&path).header("authorization", signed("GET", &path, b"")).await;
        reply.assert_status(503);
        assert!(reply.json()["message"].as_str().unwrap().starts_with("Data Kas & Bank"));
    }
    let register = "/api/v1/assets/register?status=siap";
    app.get(register).await.assert_status(403);
    let reply = app.get(register).header("authorization", signed("GET", register, b"")).await;
    reply.assert_status(503);
    assert!(reply.json()["message"].as_str().unwrap().starts_with("Daftar Aset Tetap"));
    let sales = "/api/v1/sales/documents?stage=barang&status=lunas";
    app.get(sales).await.assert_status(403);
    let reply = app.get(sales).header("authorization", signed("GET", sales, b"")).await;
    reply.assert_status(503);
    assert!(reply.json()["message"].as_str().unwrap().starts_with("Daftar Penjualan"));
    let payments = "/api/v1/purchasing/documents/payments?id=11111111-1111-4111-8111-111111111111";
    app.get(payments).await.assert_status(403);
    let reply = app.get(payments).header("authorization", signed("GET", payments, b"")).await;
    reply.assert_status(503);
    assert!(reply.json()["message"].as_str().unwrap().starts_with("Ringkasan pembayaran"));
    let assets = "/api/v1/purchasing/documents/assets?stage=tagihan&status=lunas";
    app.get(assets).await.assert_status(403);
    let reply = app.get(assets).header("authorization", signed("GET", assets, b"")).await;
    reply.assert_status(503);
    assert!(reply.json()["message"].as_str().unwrap().starts_with("Daftar Pembelian Aset"));
    for query in ["kind=pembelian", "kind=penawaran&per_page=15", "kind=penawaran&company_id=x"] {
        let path = format!("/api/v1/purchasing/documents?{query}");
        let reply = app.get(&path).header("authorization", signed("GET", &path, b"")).await;
        reply.assert_status(422);
    }
}
