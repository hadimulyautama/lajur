//! HTTP mapping only. This controller is not registered until the combined seal/ingress review.
use laravel::prelude::*;
use crate::{bootstrap::Services,business::models::{Id,Failure,period_control::Command},presentation::middleware::{gate::VerifiedBody,internal::VerifiedContext}};
use super::receiving::{success,error_response};
use std::{sync::Arc,collections::BTreeMap};
fn context(r:&Request)->Result<Arc<VerifiedContext>,Failure>{r.extension::<Arc<VerifiedContext>>().cloned().ok_or_else(Failure::forbidden)}
fn page(raw:&str,paged:bool)->Result<(u32,u32),Failure>{
 let mut f=BTreeMap::new();for(k,v)in url::form_urlencoded::parse(raw.as_bytes()){if !paged||!["page","per_page"].contains(&k.as_ref())||f.insert(k.into_owned(),v.into_owned()).is_some(){return Err(Failure::invalid("filter","Filter berulang atau tidak tersedia."))}}
 let n=|k:&str,d|f.get(k).map(|v|v.parse::<u32>().map_err(|_|Failure::invalid(k,"Halaman tidak sah."))).unwrap_or(Ok(d));Ok((n("page",1)?,n("per_page",20)?))
}
pub async fn list(s:Inject<Services>,r:Request)->Response{
 let c=match context(&r){Ok(c)=>c,Err(e)=>return error_response(e,None)};let(p,n)=match page(r.uri().query().unwrap_or(""),true){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 let(a,case)=s.scope_period_control(c);match case.list(&a,p,n).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,None)}
}
async fn single(s:Inject<Services>,r:Request,id:String,kind:&str)->Response{
 let c=match context(&r){Ok(c)=>c,Err(e)=>return error_response(e,None)};let id=match Id::parse(&id,"period_id"){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 let(p,n)=match page(r.uri().query().unwrap_or(""),kind=="history"){Ok(v)=>v,Err(e)=>return error_response(e,None)};let(a,case)=s.scope_period_control(c);
 match kind{"state"=>match case.state(&a,id).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,None)},"preview"=>match case.preview(&a,id).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,None)},_=>match case.history(&a,id,p,n).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,None)}}
}
pub async fn state(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response{single(s,r,id,"state").await}
pub async fn preview(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response{single(s,r,id,"preview").await}
pub async fn history(s:Inject<Services>,Params(id):Params<String>,r:Request)->Response{single(s,r,id,"history").await}
pub async fn apply(s:Inject<Services>,r:Request)->Response{
 let c=match context(&r){Ok(c)=>c,Err(e)=>return error_response(e,None)};
 if r.uri().query().is_some(){return error_response(Failure::invalid("filter","Simpan tidak menerima filter."),None)}
 let p=match r.extension::<VerifiedBody>().and_then(|b|serde_json::from_slice::<Command>(&b.0).ok()){Some(p)=>p,None=>return error_response(Failure::invalid("body","Permintaan kontrol periode tidak sesuai."),None)};
 let key=p.request_id.clone();let(a,case)=s.scope_period_control(c);match case.apply(&a,p).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,Some(&key))}
}
#[cfg(test)]mod tests{#[test]fn period_control_filters_cannot_change_tenant_clock_or_operation(){for q in["company_id=x","today=2025-01-01","force=true","page=1&page=2","action=close"]{assert!(super::page(q,true).is_err())}assert!(super::page("page=2",false).is_err());assert_eq!(super::page("",true).unwrap(),(1,20));}}
