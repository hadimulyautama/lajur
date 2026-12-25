//! Uses the same authenticated Purchasing preview/command endpoints and guards.
use laravel::prelude::*;
use crate::{bootstrap::Services,business::models::{Id,Failure,asset_receipt::Command,purchasing_reads::ReadKind},presentation::middleware::{gate::VerifiedBody,internal::VerifiedContext}};
use super::receiving::{success,error_response};use std::{sync::Arc,collections::BTreeMap};
pub fn is_read(raw:&str)->bool{url::form_urlencoded::parse(raw.as_bytes()).any(|(k,v)|k=="kind"&&["asset_receipt_recognition","asset_receipt_account"].contains(&v.as_ref()))}
pub fn is_command(r:&Request)->bool{r.extension::<VerifiedBody>().and_then(|b|serde_json::from_slice::<serde_json::Value>(&b.0).ok()).and_then(|v|v.get("kind").and_then(serde_json::Value::as_str).map(str::to_owned)).as_deref()==Some("asset_receipt_recognition")}
pub async fn read(s:Inject<Services>,r:Request,ctx:Arc<VerifiedContext>,kind:ReadKind,id:Option<String>)->Response{
 let mut q=BTreeMap::new();for(k,v)in url::form_urlencoded::parse(r.uri().query().unwrap_or("").as_bytes()){
  if !["kind","document_id","account_kind","q","page"].contains(&k.as_ref())||q.insert(k.into_owned(),v.into_owned()).is_some(){return error_response(Failure::invalid("filter","Filter pengakuan berulang atau tidak tersedia."),None)}}
 let(a,case,_)=s.scope_asset_receipt(ctx);
 if kind==ReadKind::Source&&q.len()==1&&q.get("kind").map(String::as_str)==Some("asset_receipt_recognition"){
  let id=match id.and_then(|s|Id::parse(&s,"document_id").ok()){Some(v)=>v,None=>return error_response(Failure::invalid("document_id","Dokumen sumber tidak sah."),None)};
  return match case.context(&a,id).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,None)};
 }
 if kind==ReadKind::Choices&&q.get("kind").map(String::as_str)==Some("asset_receipt_account"){
  let id=match q.get("document_id").and_then(|s|Id::parse(s,"document_id").ok()){Some(v)=>v,None=>return error_response(Failure::invalid("document_id","Dokumen sumber tidak sah."),None)};
  let page=match q.get("page").map(|s|s.parse::<u32>()).unwrap_or(Ok(1)){Ok(v)=>v,Err(_)=>return error_response(Failure::invalid("page","Nomor halaman tidak sah."),None)};
  return match case.choices(&a,id,q.get("account_kind").map(String::as_str).unwrap_or(""),q.get("q").map(String::as_str).unwrap_or(""),page).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,None)};
 }
 error_response(Failure::invalid("filter","Kontrak sumber pengakuan tidak sesuai."),None)
}
pub async fn command(s:Inject<Services>,r:Request,ctx:Arc<VerifiedContext>,writing:bool)->Response{
 if r.uri().query().is_some(){return error_response(Failure::invalid("filter","Tindakan ini tidak memakai filter."),None)}
 let c=match r.extension::<VerifiedBody>().and_then(|b|serde_json::from_slice::<Command>(&b.0).ok()){Some(v)=>v,None=>return error_response(Failure::invalid("body","Isian pengakuan serah terima tidak sesuai."),None)};
 let key=c.request_id.clone();let(a,case,today)=s.scope_asset_receipt(ctx);
 if writing{match case.apply(&a,c,today).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&key))}}
 else{match case.preview(&a,c,today).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&key))}}
}
