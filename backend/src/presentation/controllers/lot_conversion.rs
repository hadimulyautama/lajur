//! Maps only the closed HTTP contract; actor and principal come from signed middleware.
use super::receiving::{error_response,success};
use crate::{bootstrap::Services,business::models::{Failure,Id,purchasing::Applied,lot_conversion::*},presentation::middleware::{gate::VerifiedBody,internal::VerifiedContext}};
use laravel::prelude::*;
use std::{sync::Arc,collections::BTreeMap};
fn context(r:&Request)->Result<Arc<VerifiedContext>,Failure> {r.extension::<Arc<VerifiedContext>>().cloned().ok_or_else(Failure::forbidden)}
fn query(raw:&str,kind:ReadKind,id:Option<String>,company:Id)->Result<ReadQuery,Failure> {
    let allowed:&[&str]=match kind {ReadKind::Lots=>&["q","warehouse_id","product_id","document_revision","page","per_page"],ReadKind::Documents=>&["q","warehouse_id","product_id","page","per_page"],ReadKind::Warehouses|ReadKind::Products|ReadKind::Accounts|ReadKind::Formulas=>&["q","page","per_page"],ReadKind::History=>&["page","per_page"],_=>&[]};
    let mut f=BTreeMap::new();for(k,v)in url::form_urlencoded::parse(raw.as_bytes()) {if !allowed.contains(&k.as_ref())||f.insert(k.into_owned(),v.into_owned()).is_some(){return Err(Failure::invalid("filter","Filter berulang atau tidak tersedia."))}}
    let number=|k:&str,default:u32|f.get(k).map(|v|v.parse::<u32>().map_err(|_|Failure::invalid(k,"Nomor halaman tidak sah."))).unwrap_or(Ok(default));
    Ok(ReadQuery{company,kind,id:id.map(|v|Id::parse(&v,"id")).transpose()?,document_revision:f.get("document_revision").map(|v|v.parse::<u32>().map_err(|_|Failure::invalid("document_revision","Revisi dokumen tidak sah."))).transpose()?,warehouse_id:f.get("warehouse_id").map(|v|Id::parse(v,"warehouse_id")).transpose()?,product_id:f.get("product_id").map(|v|Id::parse(v,"product_id")).transpose()?,q:f.get("q").cloned().unwrap_or_default(),page:number("page",1)?,per_page:number("per_page",20)?})
}
fn decode(r:&Request)->Result<Command,Failure> {r.extension::<VerifiedBody>().and_then(|v|serde_json::from_slice::<Command>(&v.0).ok()).ok_or_else(||Failure::invalid("body","Format konversi lot tidak sesuai."))}
fn applied_status(p:&Applied)->u16 {if p.replayed {200}else{201}}
async fn read(s:Inject<Services>,r:Request,kind:ReadKind,id:Option<String>)->Response {
    let ctx=match context(&r){Ok(v)=>v,Err(e)=>return error_response(e,None)};
    let q=match query(r.uri().query().unwrap_or(""),kind,id,ctx.company().clone()){Ok(v)=>v,Err(e)=>return error_response(e,None)};
    let(actor,case,_)=s.scope_lot_conversion(ctx);match case.read(&actor,q).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,None)}
}
pub async fn lots(s:Inject<Services>,r:Request)->Response {read(s,r,ReadKind::Lots,None).await}
pub async fn correction_lots(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response {read(s,r,ReadKind::Lots,Some(id)).await}
pub async fn warehouses(s:Inject<Services>,r:Request)->Response {read(s,r,ReadKind::Warehouses,None).await}
pub async fn products(s:Inject<Services>,r:Request)->Response {read(s,r,ReadKind::Products,None).await}
pub async fn accounts(s:Inject<Services>,r:Request)->Response {read(s,r,ReadKind::Accounts,None).await}
pub async fn formulas(s:Inject<Services>,r:Request)->Response {read(s,r,ReadKind::Formulas,None).await}
pub async fn formula(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response {read(s,r,ReadKind::Formula,Some(id)).await}
pub async fn documents(s:Inject<Services>,r:Request)->Response {read(s,r,ReadKind::Documents,None).await}
pub async fn detail(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response {read(s,r,ReadKind::Detail,Some(id)).await}
pub async fn history(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response {read(s,r,ReadKind::History,Some(id)).await}
pub async fn request_status(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response {read(s,r,ReadKind::Request,Some(id)).await}
#[derive(Clone,Copy)]enum Operation {Preview,Apply,Cancel}
async fn command(s:Inject<Services>,r:Request,operation:Operation)->Response {
    let ctx=match context(&r){Ok(v)=>v,Err(e)=>return error_response(e,None)};
    let p=match decode(&r){Ok(v)=>v,Err(e)=>return error_response(e,None)};
    let key=p.request_id.clone();let(actor,case,today)=s.scope_lot_conversion(ctx);
    match operation {
        Operation::Preview=>match case.preview(&actor,p,today).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&key))},
        Operation::Apply=>match case.apply(&actor,p,today).await{Ok(v)=>{let status=applied_status(&v);success(v,status)},Err(e)=>error_response(e,Some(&key))},
        Operation::Cancel=>match case.cancel(&actor,p,today).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&key))}
    }
}
pub async fn preview(s:Inject<Services>,r:Request)->Response {command(s,r,Operation::Preview).await}
pub async fn apply(s:Inject<Services>,r:Request)->Response {command(s,r,Operation::Apply).await}
pub async fn cancel(s:Inject<Services>,r:Request)->Response {command(s,r,Operation::Cancel).await}

#[cfg(test)]mod tests {
    use super::*;
    use base64::{Engine,engine::general_purpose::URL_SAFE_NO_PAD};
    use hmac::{Hmac,Mac};
    use laravel::testing::MakesHttpRequests;
    use serde_json::{Value,json};
    use sha2::{Digest,Sha256};
    use std::{path::PathBuf,sync::atomic::{AtomicU64,Ordering},time::{SystemTime,UNIX_EPOCH}};
    use crate::{config::Database,presentation::middleware::{gate::Gate,internal::Verifier}};
    const BASE:&str="/api/v1/inventory/lot-conversions";
    const BOOT:&str="1234567890abcdef1234567890abcdef";
    static NONCE:AtomicU64=AtomicU64::new(100000);
    fn application()->laravel::Application {
        let config=Database::from_values("lajur-fixture.railway.internal".into(),"lajur_http_fixture".into(),PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/internal-v1.json"),r#"{"lajur_test_actor":"public-test-only"}"#.into(),false).unwrap();
        let verifier=Arc::new(Verifier::new(std::array::from_fn(|i|i as u8),BOOT.into()).unwrap());
        let gate=Gate::new(Arc::clone(&verifier));let services=Services::new(config,verifier);
        Application::configure().with_services(move |app|{app.instance(services);})
            .with_middleware(move |middleware,_|{middleware.remove::<laravel::http::middleware::TrimStrings>().remove::<laravel::http::middleware::ConvertEmptyStringsToNull>().remove::<laravel::http::middleware::SpoofMethods>().trust_hosts(["127.0.0.1","localhost"]).prepend(gate);})
            .with_routing(|routes,_|{routes.api(crate::presentation::endpoints::lot_conversion::register);})
            .replace_env(laravel::config::Env::default()).create()
    }
    fn vector()->Value {serde_json::from_str(include_str!("../../../tests/fixtures/internal-v1.json")).unwrap()}
    fn hash(value:&[u8])->String {Sha256::digest(value).iter().map(|b|format!("{b:02x}")).collect()}
    fn signed(method:&str,target:&str,body:&[u8])->String {
        let mut c=vector()["envelope"].clone();let now=SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_millis() as i64;
        c["iat_ms"]=json!(now);c["exp_ms"]=json!(now+15000);c["nonce"]=json!(URL_SAFE_NO_PAD.encode((NONCE.fetch_add(1,Ordering::Relaxed) as u128).to_be_bytes()));c["method"]=json!(method);c["target_sha256"]=json!(hash(target.as_bytes()));c["body_sha256"]=json!(hash(body));c["content_type"]=json!(if method=="POST"{"application/json"}else{""});
        let payload=URL_SAFE_NO_PAD.encode(serde_json::to_vec(&c).unwrap());let mut mac=Hmac::<Sha256>::new_from_slice(&std::array::from_fn::<_,32,_>(|i|i as u8)).unwrap();mac.update(b"lajur-internal/v1.");mac.update(payload.as_bytes());format!("LajurInternal v1.{payload}.{}",URL_SAFE_NO_PAD.encode(mac.finalize().into_bytes()))
    }
    fn valid_command()->Value {json!({"company_id":vector()["envelope"]["company"],"request_id":id(30),"event_id":id(31),"document_id":id(32),"revision":0,"action":"create","reason":"","fingerprint":null,"input":{"warehouse_id":id(100),"date":"2000-01-01","manufactured_product_id":id(101),"formula_revision":1,"reference":"QA lot HTTP","output":{"quantity":"1","unit":"kg"},"materials":[{"product_id":id(102),"unit":"kg","quantity":"1","lots":[{"lot_id":id(103),"revision":1,"quantity_base":"1"}]}],"process_costs":[],"byproducts":[],"book_allocation_basis":"","operational_allocation":null}})}
    fn id(n:u32)->Id {Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"),"id").unwrap()}
    #[test]fn query_keys_cannot_override_authority_or_supply_costs(){for raw in ["actor_id=x","company_id=x","book_method=SELECTED_LOT","price_minor=0","q=x&q=y","warehouse_id=x&warehouse_id=y","sort=sql"]{assert!(query(raw,ReadKind::Lots,None,id(2)).is_err(),"{raw}")}}
    #[test]fn reads_remain_closed_and_default_to_20(){let q=query("q=Gabah+%2B+A",ReadKind::Formulas,None,id(2)).unwrap();assert_eq!(q.page,1);assert_eq!(q.per_page,20);assert_eq!(q.q,"Gabah + A");for kind in [ReadKind::Formula,ReadKind::Detail,ReadKind::Request]{assert!(query("q=x",kind,Some(id(3).to_string()),id(2)).is_err())}assert!(query("warehouse_id=bad",ReadKind::Lots,None,id(2)).is_err());}
    #[test]fn applied_receipt_returns_created_once_and_ok_for_exact_replay(){let mut p=Applied{document_id:id(3),event_id:id(4),revision:1,number:"KL-QA".into(),replayed:false};assert_eq!(applied_status(&p),201);p.replayed=true;assert_eq!(applied_status(&p),200)}
    #[tokio::test]async fn missing_signed_context_is_rejected_even_with_forged_identity_headers(){let app=application();for suffix in ["/documents","/lots"]{let r=app.get(format!("{BASE}{suffix}")).header("x-actor",id(1).to_string()).header("x-lajur-company",id(2).to_string()).await;r.assert_status(403);assert_eq!(r.json()["code"],"forbidden");}app.post(format!("{BASE}/apply")).json(&valid_command()).await.assert_status(403);}
    #[tokio::test]async fn signed_read_routes_are_registered_and_unsealed_source_fails_before_connection(){let app=application();for suffix in ["/warehouses","/products","/accounts","/formulas","/documents"]{let target=format!("{BASE}{suffix}");let r=app.get(&target).header("authorization",signed("GET",&target,b"")).await;r.assert_status(503);assert_eq!(r.json()["code"],"unavailable");assert_eq!(r.header("cache-control"),Some("no-store"));}}
    #[tokio::test]async fn closed_read_route_and_query_cannot_disguise_an_rpc_or_authority(){let app=application();for query in ["rpc=simpan_konversi_lot72","company_id=forged","q=a&q=b","per_page=15"]{let target=format!("{BASE}/documents?{query}");let r=app.get(&target).header("authorization",signed("GET",&target,b"")).await;r.assert_status(422);}let target=format!("{BASE}/private-rpc");app.get(&target).header("authorization",signed("GET",&target,b"")).await.assert_status(404);}
    #[tokio::test]async fn write_gate_requires_fingerprint_but_preview_remains_readonly(){let app=application();let body=serde_json::to_vec(&valid_command()).unwrap();for (suffix,status) in [("/preview",503),("/apply",422),("/cancel",422)]{let target=format!("{BASE}{suffix}");let r=app.post(&target).header("authorization",signed("POST",&target,&body)).header("content-type","application/json").body(body.clone()).await;r.assert_status(status);if status==422 {assert_eq!(r.json()["fields"][0]["field"],"fingerprint");}}}
    #[tokio::test]async fn strict_wire_and_bound_signed_body_do_not_accept_client_cost_or_actor(){let app=application();for injection in ["actor_id","book_method","lot_price_minor"]{let mut p=valid_command();p["input"][injection]=json!("forged");let body=serde_json::to_vec(&p).unwrap();let target=format!("{BASE}/preview");let r=app.post(&target).header("authorization",signed("POST",&target,&body)).header("content-type","application/json").body(body).await;r.assert_status(422);assert_eq!(r.json()["fields"][0]["field"],"body");}}
    #[tokio::test]async fn valid_write_is_still_fail_closed_until_registry_is_sealed(){let app=application();let mut p=valid_command();p["fingerprint"]=json!("a".repeat(64));let body=serde_json::to_vec(&p).unwrap();for suffix in ["/apply","/cancel"]{let target=format!("{BASE}{suffix}");let r=app.post(&target).header("authorization",signed("POST",&target,&body)).header("content-type","application/json").body(body.clone()).await;r.assert_status(503);assert_eq!(r.json()["code"],"unavailable");assert_eq!(r.json()["request_id"],p["request_id"]);}}
    #[tokio::test]async fn correction_lot_route_binds_document_revision_and_current_picker_cannot_borrow_it(){
        let app=application();let filters=format!("warehouse_id={}&product_id={}",id(100),id(102));
        for (suffix,status) in [(format!("/documents/{}/lots?{filters}",id(120)),422),(format!("/documents/{}/lots?{filters}&document_revision=0",id(120)),422),(format!("/documents/{}/lots?{filters}&document_revision=1&page=2&per_page=10",id(120)),503),(format!("/lots?{filters}&document_revision=1"),422)]{
            let target=format!("{BASE}{suffix}");app.get(&target).header("authorization",signed("GET",&target,b"")).await.assert_status(status);
        }
    }
}

fn availability_query(raw:&str,lots:bool,company:Id)->Result<AvailabilityQuery,Failure>{
    let mut fields=BTreeMap::new();
    for(k,v)in url::form_urlencoded::parse(raw.as_bytes()){
        let allowed=matches!(k.as_ref(),"warehouse_id"|"date"|"manufactured_product_id"|"formula_revision")
            ||lots&&matches!(k.as_ref(),"product_id"|"q"|"page"|"per_page");
        if !allowed||fields.insert(k.into_owned(),v.into_owned()).is_some(){return Err(Failure::invalid("filter","Filter berulang atau tidak tersedia."))}
    }
    let required=|key:&str|fields.get(key).cloned().ok_or_else(||Failure::invalid(key,"Lengkapi konteks konversi."));
    let number=|key:&str,default:u32|fields.get(key).map(|v|v.parse::<u32>().map_err(|_|Failure::invalid(key,"Bilangan tidak sah."))).unwrap_or(Ok(default));
    Ok(AvailabilityQuery{company,warehouse:Id::parse(&required("warehouse_id")?,"warehouse_id")?,
        date:required("date")?,formula:Id::parse(&required("manufactured_product_id")?,"manufactured_product_id")?,
        formula_revision:required("formula_revision")?.parse().map_err(|_|Failure::invalid("formula_revision","Revisi tidak sah."))?,
        product:if lots{Some(Id::parse(&required("product_id")?,"product_id")?)}else{None},
        q:fields.get("q").cloned().unwrap_or_default(),page:number("page",1)?,per_page:number("per_page",20)?})
}
async fn read_availability(s:Inject<Services>,r:Request,lots:bool)->Response{
    let ctx=match context(&r){Ok(v)=>v,Err(e)=>return error_response(e,None)};
    let q=match availability_query(r.uri().query().unwrap_or(""),lots,ctx.company().clone()){Ok(v)=>v,Err(e)=>return error_response(e,None)};
    let(actor,case,today)=s.scope_lot_conversion(ctx);
    match case.availability(&actor,q,today).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,None)}
}
pub async fn availability(s:Inject<Services>,r:Request)->Response{read_availability(s,r,false).await}
pub async fn available_lots(s:Inject<Services>,r:Request)->Response{read_availability(s,r,true).await}

#[cfg(test)]mod availability_http_tests {
    use super::*;
    fn company()->Id{Id::parse("22222222-1111-4111-8111-111111111111","company").unwrap()}
    const Q:&str="warehouse_id=33333333-1111-4111-8111-111111111111&date=2026-12-10&manufactured_product_id=44444444-1111-4111-8111-111111111111&formula_revision=1";
    #[test]fn read_context_cannot_override_identity_or_supply_capacity(){
        assert!(availability_query(Q,false,company()).is_ok());
        for extra in ["company_id=x","actor_id=x","quantity=10000","available_quantity_base=10000","unit_ratio=25","date=2026-12-09","q=lot"]{
            assert!(availability_query(&format!("{Q}&{extra}"),false,company()).is_err(),"{extra}");
        }
        assert!(availability_query(Q,true,company()).is_err());
        let q=availability_query(&format!("{Q}&product_id=55555555-1111-4111-8111-111111111111&page=2"),true,company()).unwrap();assert_eq!(q.page,2);assert_eq!(q.per_page,20);
    }
}
