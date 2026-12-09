//! HTTP mapping only: verified context -> use case -> contracted reply.
use super::receiving::{error_response,success};
use crate::{bootstrap::Services,business::models::{Failure,Id,advances::*},presentation::middleware::{gate::VerifiedBody,internal::VerifiedContext}};
use laravel::prelude::*;
use std::{sync::Arc,collections::BTreeMap};
fn context(r:&Request)->Result<Arc<VerifiedContext>,Failure>{r.extension::<Arc<VerifiedContext>>().cloned().ok_or_else(Failure::forbidden)}
fn query(raw:&str,kind:ReadKind,id:Option<String>,order:Option<String>,company:Id)->Result<ReadQuery,Failure>{
 let allowed:&[&str]=match kind{ReadKind::Documents=>&["q","kind","page","per_page"],ReadKind::Invoices=>&["q","page","per_page"],ReadKind::Accounts=>&["q","kind","page","per_page"],ReadKind::History=>&["page","per_page"],_=>&[]};
 let mut fields=BTreeMap::new();for(k,v)in url::form_urlencoded::parse(raw.as_bytes()){if !allowed.contains(&k.as_ref())||fields.insert(k.into_owned(),v.into_owned()).is_some(){return Err(Failure::invalid("filter","Filter berulang atau tidak tersedia."))}}
 let number=|k:&str,default:u32|fields.get(k).map(|v|v.parse::<u32>().map_err(|_|Failure::invalid(k,"Nomor halaman tidak sah."))).unwrap_or(Ok(default));
 let document_kind=if kind==ReadKind::Documents{match fields.get("kind").map(String::as_str){None=>None,Some("advance")=>Some(Kind::Advance),Some("allocation")=>Some(Kind::Allocation),_=>return Err(Failure::invalid("kind","Jenis dokumen tidak tersedia."))}}else{None};
 let account_kind=if kind==ReadKind::Accounts{Some(match fields.get("kind").map(String::as_str){Some("cash")=>AccountKind::Cash,Some("advance")=>AccountKind::Advance,_=>return Err(Failure::invalid("kind","Pilih jenis akun."))})}else{None};
 Ok(ReadQuery{company,kind,id:id.map(|v|Id::parse(&v,"id")).transpose()?,order_id:order.map(|v|Id::parse(&v,"order_id")).transpose()?,document_kind,account_kind,q:fields.get("q").cloned().unwrap_or_default(),page:number("page",1)?,per_page:number("per_page",20)?})
}
async fn read(s:Inject<Services>,r:Request,kind:ReadKind,id:Option<String>,order:Option<String>)->Response{
 let ctx=match context(&r){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 let q=match query(r.uri().query().unwrap_or(""),kind,id,order,ctx.company().clone()){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 let(actor,case,_)=s.scope_advances(ctx);match case.read(&actor,q).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,None)}
}
pub async fn order(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response{read(s,r,ReadKind::Order,None,Some(id)).await}
pub async fn documents(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response{read(s,r,ReadKind::Documents,None,Some(id)).await}
pub async fn invoices(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response{read(s,r,ReadKind::Invoices,None,Some(id)).await}
pub async fn invoice(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response{read(s,r,ReadKind::Invoice,Some(id),None).await}
pub async fn choices(s:Inject<Services>,r:Request)->Response{read(s,r,ReadKind::Accounts,None,None).await}
pub async fn detail(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response{read(s,r,ReadKind::Detail,Some(id),None).await}
pub async fn history(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response{read(s,r,ReadKind::History,Some(id),None).await}
pub async fn request_status(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response{read(s,r,ReadKind::Request,Some(id),None).await}
async fn command(s:Inject<Services>,r:Request,writing:bool)->Response{
 let ctx=match context(&r){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 let p=match r.extension::<VerifiedBody>().and_then(|v|serde_json::from_slice::<Command>(&v.0).ok()){Some(v)=>v,None=>return error_response(Failure::invalid("body","Format atau kolom DP Pembelian tidak sesuai."),None)};
 let key=p.request_id.clone();let(actor,case,today)=s.scope_advances(ctx);
 if writing{match case.apply(&actor,p,today).await{Ok(v)=>{let status=if v.replayed{200}else{201};success(v,status)},Err(e)=>error_response(e,Some(&key))}}
 else{match case.preview(&actor,p,today).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&key))}}
}
pub async fn preview(s:Inject<Services>,r:Request)->Response{command(s,r,false).await}
pub async fn apply(s:Inject<Services>,r:Request)->Response{command(s,r,true).await}
#[cfg(test)]mod tests{use super::*;
 fn company()->Id{Id::parse("11111111-1111-4111-8111-111111111111","company").unwrap()}
 #[test]fn filters_do_not_accept_client_actor_company_or_sql(){for raw in["actor_id=x","company_id=x","page=1&page=2","limit=100000","sort=sql"]{assert!(query(raw,ReadKind::Documents,None,None,company()).is_err());}}
 #[test]fn defaults_are_twenty_and_first_page(){let q=query("q=nama%20pemasok",ReadKind::Documents,None,None,company()).unwrap();assert_eq!(q.page,1);assert_eq!(q.per_page,20);assert_eq!(q.q,"nama pemasok");}
 #[test]fn accounts_are_bounded_by_explicit_type(){assert!(query("",ReadKind::Accounts,None,None,company()).is_err());assert_eq!(query("kind=advance",ReadKind::Accounts,None,None,company()).unwrap().account_kind,Some(AccountKind::Advance));}
}

/// Terminalise only an uncommitted request. Applied transactions are returned
/// as ACKs; no source transaction is deleted or reversed by this endpoint.
pub async fn cancel(s:Inject<Services>,r:Request)->Response{
 let ctx=match context(&r){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 let p=match r.extension::<VerifiedBody>().and_then(|v|serde_json::from_slice::<Command>(&v.0).ok()){Some(v)=>v,None=>return error_response(Failure::invalid("body","Isian permintaan asli wajib."),None)};
 let key=p.request_id.clone();let(actor,case,today)=s.scope_advances(ctx);
 match case.cancel(&actor,p,today).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&key))}
}
