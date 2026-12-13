//! Closed HTTP query mapping; authenticated company is never browser-supplied.
use laravel::prelude::*;
use crate::{bootstrap::Services,business::models::{Id,Failure,canonical_reports::Query},presentation::middleware::internal::VerifiedContext};
use super::receiving::{success,error_response};use std::{sync::Arc,collections::BTreeMap};
pub fn query(raw:&str,company:Id)->Result<Query,Failure>{let mut f=BTreeMap::new();for(k,v)in url::form_urlencoded::parse(raw.as_bytes()){
 if !["kind","from","to","q","page","per_page"].contains(&k.as_ref())||f.insert(k.into_owned(),v.into_owned()).is_some(){return Err(Failure::invalid("filter","Filter laporan berulang atau tidak tersedia."))}}
 let required=|k:&str|f.get(k).cloned().ok_or_else(||Failure::invalid(k,"Pilih tanggal dan laporan."));
 let number=|k:&str,d|f.get(k).map(|v|v.parse::<u32>().map_err(|_|Failure::invalid(k,"Halaman tidak sah."))).unwrap_or(Ok(d));
 Ok(Query{company,kind:required("kind")?,from:required("from")?,to:required("to")?,q:f.get("q").cloned().unwrap_or_default(),page:number("page",1)?,per_page:number("per_page",20)?})}
pub async fn snapshot(s:Inject<Services>,r:Request)->Response{let c=match r.extension::<Arc<VerifiedContext>>().cloned(){Some(v)=>v,None=>return error_response(Failure::forbidden(),None)};
 let q=match query(r.uri().query().unwrap_or(""),c.company().clone()){Ok(v)=>v,Err(e)=>return error_response(e,None)};
 let(a,case)=s.scope_canonical_reports(c);match case.read(&a,q).await{Ok(v)=>success(v,200),Err(e)=>error_response(e,None)}}

#[cfg(test)]mod tests{use super::*;fn id()->Id{Id::parse("11111111-1111-4111-8111-111111111111","id").unwrap()}
 #[test]fn canonical_reports_query_is_closed(){for q in["kind=cash&from=2025-12-01&to=2025-12-31&company_id=x","kind=cash&from=x&to=y&page=1&page=2","kind=cash&from=x&to=y&as_of=2025-12-31","kind=cash&from=x&to=y&rpc=private"]{assert!(query(q,id()).is_err())}}
 #[test]fn canonical_reports_default_is_twenty_and_filter_bytes_preserved(){let q=query("kind=cash&from=2025-12-01&to=2025-12-31&q=%2B",id()).unwrap();assert_eq!((q.page,q.per_page),(1,20));assert_eq!(q.q,"+");}
}
