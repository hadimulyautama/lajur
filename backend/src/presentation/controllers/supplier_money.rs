//! HTTP input/output mapping only. SQL and source authorization stay in persistence/business.
use super::receiving::{error_response,success};
use crate::{bootstrap::Services,business::models::{Failure,Id,supplier_money::*},presentation::middleware::{gate::VerifiedBody,internal::VerifiedContext}};
use laravel::prelude::*;
use std::{sync::Arc,collections::BTreeMap};
fn context(r:&Request)->Result<Arc<VerifiedContext>,Failure> {r.extension::<Arc<VerifiedContext>>().cloned().ok_or_else(Failure::forbidden)}
fn query(raw:&str,kind:ReadKind,id:Option<String>,company:Id)->Result<ReadQuery,Failure> {
 let allowed:&[&str]=match kind {ReadKind::Documents=>&["q","supplier_id","kind","page","per_page"],ReadKind::Advances|ReadKind::Invoices=>&["q","supplier_id","page","per_page"],ReadKind::Accounts|ReadKind::Suppliers=>&["q","page","per_page"],ReadKind::History=>&["page","per_page"],_=>&[]};
 let mut f=BTreeMap::new();for(k,v)in url::form_urlencoded::parse(raw.as_bytes()) {if !allowed.contains(&k.as_ref())||f.insert(k.into_owned(),v.into_owned()).is_some(){return Err(Failure::invalid("filter","Filter berulang atau tidak tersedia."))}}
 let number=|k:&str,default:u32|f.get(k).map(|v|v.parse::<u32>().map_err(|_|Failure::invalid(k,"Nomor halaman tidak sah."))).unwrap_or(Ok(default));
 let document_kind=match f.get("kind").map(String::as_str) {None=>None,Some("advance_refund")=>Some(Kind::AdvanceRefund),Some("batch_payment")=>Some(Kind::BatchPayment),_=>return Err(Failure::invalid("kind","Jenis transaksi tidak tersedia."))};
 Ok(ReadQuery {company,kind,id:id.map(|v|Id::parse(&v,"id")).transpose()?,supplier:f.get("supplier_id").map(|v|Id::parse(v,"supplier_id")).transpose()?,document_kind,q:f.get("q").cloned().unwrap_or_default(),page:number("page",1)?,per_page:number("per_page",20)?})
}
async fn read(s:Inject<Services>,r:Request,kind:ReadKind,id:Option<String>)->Response {
 let ctx=match context(&r){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 let q=match query(r.uri().query().unwrap_or(""),kind,id,ctx.company().clone()){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 let(actor,case,_)=s.scope_supplier_money(ctx);match case.read(&actor,q).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,None)}
}
pub async fn advances(s:Inject<Services>,r:Request)->Response {read(s,r,ReadKind::Advances,None).await}
pub async fn invoices(s:Inject<Services>,r:Request)->Response {read(s,r,ReadKind::Invoices,None).await}
pub async fn suppliers(s:Inject<Services>,r:Request)->Response {read(s,r,ReadKind::Suppliers,None).await}
pub async fn accounts(s:Inject<Services>,r:Request)->Response {read(s,r,ReadKind::Accounts,None).await}
pub async fn documents(s:Inject<Services>,r:Request)->Response {read(s,r,ReadKind::Documents,None).await}
pub async fn detail(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response {read(s,r,ReadKind::Detail,Some(id)).await}
pub async fn history(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response {read(s,r,ReadKind::History,Some(id)).await}
pub async fn request_status(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response {read(s,r,ReadKind::Request,Some(id)).await}
// Direct paid-source reads share the existing signed context, company guard and DAO.
fn direct_query(raw:&str,kind:crate::business::models::direct_goods_money::ReadKind,company:Id)->Result<crate::business::models::direct_goods_money::ReadQuery,Failure>{
 use crate::business::models::direct_goods_money::{ReadKind,ReadQuery};
 let allowed:&[&str]=match kind{ReadKind::PaidAdvances=>&["q","supplier_id","page","per_page"],ReadKind::Defaults=>&[]};
 let mut f=BTreeMap::new();
 for(k,v)in url::form_urlencoded::parse(raw.as_bytes()){
  if !allowed.contains(&k.as_ref())||f.insert(k.into_owned(),v.into_owned()).is_some(){
   return Err(Failure::invalid("filter","Filter berulang atau tidak tersedia."))
  }
 }
 let number=|key:&str,default:u32|f.get(key).map(|v|v.parse::<u32>().map_err(|_|Failure::invalid(key,"Nomor halaman tidak sah."))).unwrap_or(Ok(default));
 Ok(ReadQuery{company,kind,supplier:f.get("supplier_id").map(|v|Id::parse(v,"supplier_id")).transpose()?,
 q:f.get("q").cloned().unwrap_or_default(),page:number("page",1)?,per_page:number("per_page",20)?})
}
async fn direct_read(s:Inject<Services>,r:Request,kind:crate::business::models::direct_goods_money::ReadKind)->Response{
 let ctx=match context(&r){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 let q=match direct_query(r.uri().query().unwrap_or(""),kind,ctx.company().clone()){
  Ok(v)=>v,Err(e)=>return error_response(e,None)
 };
 let(actor,case,_)=s.scope_direct_goods_money(ctx);
 match case.read(&actor,q).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,None)}
}
pub async fn direct_goods_advances(s:Inject<Services>,r:Request)->Response{
 direct_read(s,r,crate::business::models::direct_goods_money::ReadKind::PaidAdvances).await
}
pub async fn purchase_defaults(s:Inject<Services>,r:Request)->Response{
 direct_read(s,r,crate::business::models::direct_goods_money::ReadKind::Defaults).await
}

pub async fn supplier_credit_default(s:Inject<Services>,r:Request)->Response {
 let ctx=match context(&r){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 if r.uri().query().is_some(){return error_response(Failure::invalid("filter","Pengaturan memakai perusahaan pada sesi."),None)}
 let(actor,case)=s.scope_purchase_policy(ctx);
 match case.read_credit_default(&actor).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,None)}
}
pub async fn purchase_policy(s:Inject<Services>,r:Request)->Response {
 let ctx=match context(&r){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 if r.uri().query().is_some(){return error_response(Failure::invalid("filter","Pengaturan memakai perusahaan pada sesi."),None)}
 let(actor,case)=s.scope_purchase_policy(ctx);
 match case.read(&actor).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,None)}
}
pub async fn purchase_policy_status(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response {
 let ctx=match context(&r){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 let key=match Id::parse(&id,"request_id"){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 if r.uri().query().is_some(){return error_response(Failure::invalid("filter","Status memakai identitas permintaan."),Some(&key))}
 let(actor,case)=s.scope_purchase_policy(ctx);
 match case.status(&actor,key.clone()).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&key))}
}
#[derive(serde::Deserialize)]
#[serde(untagged)]
enum MoneyCommand {
 Defaults(crate::business::models::purchase_policy::DefaultCommand),
 CreditDefault(crate::business::models::purchase_policy::CreditDefaultCommand),
 Policy(crate::business::models::purchase_policy::Command),
 Legacy(Command),
 Direct(crate::business::models::direct_goods_money::Command),
}
async fn command(s:Inject<Services>,r:Request,operation:u8)->Response {
 let ctx=match context(&r){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 let p=match r.extension::<VerifiedBody>().and_then(|v|serde_json::from_slice::<MoneyCommand>(&v.0).ok()) {Some(v)=>v,None=>return error_response(Failure::invalid("body","Format transaksi pemasok tidak sesuai."),None)};
 match p {
  MoneyCommand::Defaults(p)=>{
   let key=p.request_id.clone();
   if operation!=1{return error_response(Failure::invalid("kind","Pemetaan akun hanya memakai Simpan."),Some(&key))}
   let(actor,case)=s.scope_purchase_policy(ctx);
   match case.apply_defaults(&actor,p).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&key))}
  }
  MoneyCommand::CreditDefault(p)=>{
   let key=p.request_id.clone();
   if operation!=1{return error_response(Failure::invalid("kind","Pemetaan akun hanya memakai Simpan."),Some(&key))}
   let(actor,case)=s.scope_purchase_policy(ctx);
   match case.apply_credit_default(&actor,p).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&key))}
  }
  MoneyCommand::Policy(p)=>{
   let key=p.request_id.clone();
   if operation!=1{return error_response(Failure::invalid("kind","Pengaturan hanya memakai Simpan dan pemeriksaan status."),Some(&key))}
   let(actor,case)=s.scope_purchase_policy(ctx);
   match case.apply(&actor,p).await{Ok(v)=>{let status=if v.replayed{200}else{201};success(v,status)},Err(e)=>error_response(e,Some(&key))}
  }
  MoneyCommand::Legacy(p)=>{
   let key=p.request_id.clone();let(actor,case,today)=s.scope_supplier_money(ctx);
   match operation {
    0=>match case.preview(&actor,p,today).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&key))},
    1=>match case.apply(&actor,p,today).await{Ok(v)=>{let status=if v.replayed{200}else{201};success(v,status)},Err(e)=>error_response(e,Some(&key))},
    _=>match case.cancel(&actor,p,today).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&key))}
   }
  }
  MoneyCommand::Direct(p)=>{
   let key=p.request_id.clone();let(actor,case,today)=s.scope_direct_goods_money(ctx);
   match operation {
    0=>match case.preview(&actor,p,today).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&key))},
    1=>match case.apply(&actor,p,today).await{Ok(v)=>{let status=if v.replayed{200}else{201};success(v,status)},Err(e)=>error_response(e,Some(&key))},
    _=>match case.cancel(&actor,p,today).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&key))}
   }
  }
 }
}
pub async fn preview(s:Inject<Services>,r:Request)->Response {command(s,r,0).await}
pub async fn apply(s:Inject<Services>,r:Request)->Response {command(s,r,1).await}
pub async fn cancel(s:Inject<Services>,r:Request)->Response {command(s,r,2).await}
#[cfg(test)]mod tests {
 use super::*;
 fn company()->Id {Id::parse("11111111-1111-4111-8111-111111111111","company").unwrap()}
 #[test]fn selectors_do_not_accept_authority_or_duplicate_query_keys() {for raw in ["actor_id=x","company_id=x","supplier_id=x&supplier_id=y","q=x&q=y","sort=sql","per_page=all"] {assert!(query(raw,ReadKind::Documents,None,company()).is_err());}}
 #[test]fn parser_defaults_are_bounded_and_kind_is_closed() {let q=query("q=pemasok+contoh",ReadKind::Documents,None,company()).unwrap();assert_eq!(q.page,1);assert_eq!(q.per_page,20);assert_eq!(q.q,"pemasok contoh");assert!(query("kind=refund",ReadKind::Documents,None,company()).is_err());assert!(query("q=x",ReadKind::Request,Some(company().to_string()),company()).is_err());}
}
