use laravel::prelude::*;
use crate::{bootstrap::Services,business::models::{Failure,closing_preview::Query},presentation::middleware::internal::VerifiedContext};
use super::receiving::{success,error_response};
use std::{sync::Arc,collections::BTreeMap};
pub fn query(raw:&str,company:crate::business::models::Id)->Result<Query,Failure>{
 let mut f=BTreeMap::new();for(k,v)in url::form_urlencoded::parse(raw.as_bytes()) {if !["period","page","account_page","per_page"].contains(&k.as_ref())||f.insert(k.into_owned(),v.into_owned()).is_some(){return Err(Failure::invalid("filter","Filter berulang atau tidak tersedia."))}}
 let n=|name:&str,default|f.get(name).map(|v|v.parse::<u32>().map_err(|_|Failure::invalid(name,"Nomor halaman tidak sah."))).unwrap_or(Ok(default));
 Ok(Query{company,period:f.get("period").cloned().ok_or_else(||Failure::invalid("period","Pilih periode."))?,page:n("page",1)?,account_page:n("account_page",1)?,per_page:n("per_page",20)?})
}
pub async fn snapshot(s:Inject<Services>,r:Request)->Response{
 let ctx=match r.extension::<Arc<VerifiedContext>>().cloned(){Some(c)=>c,None=>return error_response(Failure::forbidden(),None)};
 let q=match query(r.uri().query().unwrap_or(""),ctx.company().clone()){Ok(q)=>q,Err(e)=>return error_response(e,None)};
 let(actor,case)=s.scope_closing_preview(ctx);match case.read(&actor,q).await{Ok(p)=>success(p,200),Err(e)=>error_response(e,None)}
}
#[cfg(test)]mod tests{
 use super::*;
 fn id()->crate::business::models::Id{crate::business::models::Id::parse("11111111-1111-4111-8111-111111111111","id").unwrap()}
 #[test]fn closing_preview_filters_cannot_change_actor_clock_or_mode(){for s in["period=2026-12&company_id=x","period=2026-12&as_of=2027-01-01","period=2026-12&period=2026-11","period=2026-12&action=close","period=2026-12&page=1&page=2","period=2026-12&rpc=private"]{assert!(query(s,id()).is_err(),"{s}")}}
 #[test]fn closing_preview_defaults_and_page_filters(){let q=query("period=2026-12",id()).unwrap();assert_eq!((q.page,q.account_page,q.per_page),(1,1,20));assert_eq!(q.period,"2026-12");}
}
