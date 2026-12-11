//! Parse the closed HTTP contract; authority and all financial rules stay server side.
use super::receiving::{error_response,success};
use crate::{bootstrap::Services,business::models::{Failure,Id,sales_returns::*},presentation::middleware::{gate::VerifiedBody,internal::VerifiedContext}};
use laravel::prelude::*;
use std::{collections::BTreeMap,sync::Arc};
fn context(r:&Request)->Result<Arc<VerifiedContext>,Failure>{r.extension::<Arc<VerifiedContext>>().cloned().ok_or_else(Failure::forbidden)}
fn query(raw:&str,kind:ReadKind,id:Option<String>,company:Id)->Result<ReadQuery,Failure>{
 let allowed:&[&str]=match kind{
  ReadKind::Documents=>&["q","status","page","per_page"],
  ReadKind::Sources=>&["q","page","per_page"],
  ReadKind::Choices=>&["q","page","per_page","selected"],
  ReadKind::History=>&["page","per_page"],
  ReadKind::Source=>&["excluding_document"],_=>&[]};
 let mut f=BTreeMap::new();for(k,v)in url::form_urlencoded::parse(raw.as_bytes()){
  if !allowed.contains(&k.as_ref())||f.insert(k.into_owned(),v.into_owned()).is_some(){return Err(Failure::invalid("filter","Filter berulang atau tidak tersedia."));}
 }
 let number=|key:&str,default:u32|f.get(key).map(|v|v.parse::<u32>().map_err(|_|Failure::invalid(key,"Nomor halaman tidak sah."))).unwrap_or(Ok(default));
 let identifier=|key:&str|f.get(key).map(|v|Id::parse(v,key)).transpose();
 let status=match f.get("status").map(String::as_str){None=>None,Some("active")=>Some(Status::Active),Some("deleted")=>Some(Status::Deleted),_=>return Err(Failure::invalid("status","Status retur tidak tersedia."))};
 Ok(ReadQuery{company,kind,id:id.map(|v|Id::parse(&v,"id")).transpose()?,excluding_document:identifier("excluding_document")?,selected:identifier("selected")?,q:f.get("q").cloned().unwrap_or_default(),status,page:number("page",1)?,per_page:number("per_page",20)?})
}
async fn read(s:Inject<Services>,r:Request,kind:ReadKind,id:Option<String>)->Response{
 let ctx=match context(&r){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 let q=match query(r.uri().query().unwrap_or(""),kind,id,ctx.company().clone()){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 let(actor,case)=s.scope_sales_returns(ctx);match case.read(&actor,q).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,None)}
}
pub async fn documents(s:Inject<Services>,r:Request)->Response{read(s,r,ReadKind::Documents,None).await}
pub async fn document(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response{read(s,r,ReadKind::Document,Some(id)).await}
pub async fn sources(s:Inject<Services>,r:Request)->Response{read(s,r,ReadKind::Sources,None).await}
pub async fn source(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response{read(s,r,ReadKind::Source,Some(id)).await}
pub async fn choices(s:Inject<Services>,r:Request)->Response{read(s,r,ReadKind::Choices,None).await}
pub async fn history(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response{read(s,r,ReadKind::History,Some(id)).await}
pub async fn request_status(s:Inject<Services>,r:Request)->Response{command(s,r,2).await}
async fn command(s:Inject<Services>,r:Request,operation:u8)->Response{
 let ctx=match context(&r){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 let c=match r.extension::<VerifiedBody>().and_then(|v|serde_json::from_slice::<Command>(&v.0).ok()){Some(v)=>v,None=>return error_response(Failure::invalid("body","Format atau kolom retur tidak sesuai."),None)};
 let request=c.request_id.clone();let(actor,case)=s.scope_sales_returns(ctx);
 if operation==1{match case.apply(&actor,c).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&request))}}
 else if operation==2{match case.status(&actor,c).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&request))}}
 else{match case.preview(&actor,c).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&request))}}
}
pub async fn preview(s:Inject<Services>,r:Request)->Response{command(s,r,0).await}
pub async fn apply(s:Inject<Services>,r:Request)->Response{command(s,r,1).await}
#[cfg(test)]mod tests{
 use super::*;
 fn company()->Id{Id::parse("11111111-1111-4111-8111-111111111111","company").unwrap()}
 #[test]fn no_authority_or_sql_can_be_inserted_as_a_selector(){for raw in["actor_id=x","company_id=x","q=x&q=y","order_by=sql","per_page=all","excluding_document=x"]{assert!(query(raw,ReadKind::Documents,None,company()).is_err());}}
 #[test]fn defaults_and_status_contract_are_explicit(){let q=query("q=beras+contoh",ReadKind::Documents,None,company()).unwrap();assert_eq!((q.page,q.per_page),(1,20));assert_eq!(q.q,"beras contoh");assert!(query("status=paid",ReadKind::Documents,None,company()).is_err());assert!(query("q=x",ReadKind::Source,Some(company().to_string()),company()).is_err());}
 #[test]fn correction_exclusion_is_only_a_typed_source_context(){assert!(query("excluding_document=11111111-1111-4111-8111-111111111111",ReadKind::Source,Some(company().to_string()),company()).unwrap().excluding_document.is_some());assert!(query("excluding_document=x",ReadKind::Source,Some(company().to_string()),company()).is_err());}
}
