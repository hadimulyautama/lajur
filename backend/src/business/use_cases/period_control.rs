//! Business authorization and reply invariants. Persistence owns one atomic transaction.
use crate::business::{models::{Actor,Id,Failure,period_control::*},ports::period_control::PeriodRepository,services::input::{Day,text_lines}};
fn bad()->Failure{Failure{code:"unavailable",field:String::new(),message:"Kontrol periode belum dapat diverifikasi. Periksa hasil permintaan yang sama."}}
fn admin(a:&Actor)->Result<(),Failure>{if a.company_admin{Ok(())}else{Err(Failure::forbidden())}}
pub fn validate(a:&Actor,c:Command)->Result<Validated,Failure>{
 admin(a)?;if a.company!=c.company_id{return Err(Failure::forbidden())}
 text_lines(&c.reason,1000,true,"reason")?;
 if c.expected_revision>2147483646{return Err(Failure::invalid("expected_revision","Muat ulang status periode."))}
 if (c.action==Action::Reopen)!=c.closed_event_id.is_some(){return Err(Failure::invalid("closed_event_id","Pilih sumber penguncian yang sesuai."))}
 Ok(Validated(c))
}
fn state(a:&Actor,s:&State)->Result<(),Failure>{
 if s.company_id!=a.company{return Err(Failure::forbidden())}
 let start=Day::parse(&s.start,"start").map_err(|_|bad())?;let end=Day::parse(&s.end,"end").map_err(|_|bad())?;
 if start>end||s.timezone!="Asia/Jakarta"||s.open==s.closed_event_id.is_some()||s.revision>2147483647{return Err(bad())}Ok(())
}
fn event(e:&Event)->Result<(),Failure>{
 let baseline=e.kind==EventKind::Baseline;
 if (baseline!=(e.revision==0))||baseline!=e.previous_event_id.is_none()
 ||e.evaluation_fingerprint.len()!=64||!e.evaluation_fingerprint.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b))
 ||Day::parse(&e.start,"start").is_err()||Day::parse(&e.end,"end").is_err()||e.start>e.end
 ||e.evaluated_at.is_empty()||e.recorded_at.is_empty(){return Err(bad())}
 match e.kind{EventKind::Close if !e.before_open||e.after_open||e.active_close_id.as_ref()!=Some(&e.event_id)||e.source_close_id.is_some()=>Err(bad()),EventKind::Reopen if e.before_open||!e.after_open||e.source_close_id.is_none()||e.active_close_id.is_some()=>Err(bad()),EventKind::Baseline if e.before_open!=e.after_open=>Err(bad()),_=>Ok(())}
}
fn paging(page:u32,size:u32)->Result<(),Failure>{if page==0||page>999999||![10,20,50,100].contains(&size){Err(Failure::invalid("page","Pilih halaman dan jumlah10,20,50 atau100."))}else{Ok(())}}
fn page<T>(v:&Page<T>,p:u32,s:u32)->Result<(),Failure>{if v.page!=p||v.per_page!=s||v.rows.len()>s as usize||v.rows.len()as u64>v.total{Err(bad())}else{Ok(())}}
pub struct PeriodControl<R>(pub R);
impl<R:PeriodRepository> PeriodControl<R>{
 pub async fn state(&self,a:&Actor,id:Id)->Result<State,Failure>{admin(a)?;let v=self.0.state(a,&id).await?;state(a,&v)?;if v.period_id!=id{return Err(bad())}Ok(v)}
 pub async fn list(&self,a:&Actor,p:u32,s:u32)->Result<Page<State>,Failure>{admin(a)?;paging(p,s)?;let v=self.0.list(a,p,s).await?;page(&v,p,s)?;for r in &v.rows{state(a,r)?}Ok(v)}
 pub async fn history(&self,a:&Actor,id:Id,p:u32,s:u32)->Result<Page<Event>,Failure>{admin(a)?;paging(p,s)?;let v=self.0.history(a,&id,p,s).await?;page(&v,p,s)?;let mut previous=None;for r in &v.rows{event(r)?;if r.period_id!=id||previous.is_some_and(|n|n<=r.revision){return Err(bad())}previous=Some(r.revision)}Ok(v)}
 pub async fn preview(&self,a:&Actor,id:Id)->Result<Readiness,Failure>{
  admin(a)?;let mut v=self.0.preview(a,&id).await?;state(a,&v.current)?;
  if v.current.period_id!=id{return Err(bad())}
  super::closing_preview::validate_snapshot(a,&mut v.snapshot,&v.current.start,&v.current.end,1,1,20)?;
  Ok(v)
 }
 pub async fn apply(&self,a:&Actor,c:Command)->Result<Applied,Failure>{
  let p=validate(a,c)?;let v=self.0.apply(a,&p).await?;state(a,&v.current)?;event(&v.receipt)?;let c=p.command();let e=&v.receipt;
  if e.request_id.as_ref()!=Some(&c.request_id)||e.period_id!=c.period_id||v.current.period_id!=c.period_id||e.observed_actor_id!=a.id||e.reason!=c.reason||e.revision!=c.expected_revision+1
  ||e.source_close_id!=c.closed_event_id||!matches!((c.action,e.kind),(Action::Close,EventKind::Close)|(Action::Reopen,EventKind::Reopen))
  ||e.start!=v.current.start||e.end!=v.current.end||e.revision>v.current.revision||(e.revision==v.current.revision&&e.after_open!=v.current.open)||(!v.replayed&&(e.revision!=v.current.revision||e.after_open!=v.current.open)){return Err(bad())}
  Ok(v)
 }
}
#[cfg(test)]mod tests{
 use super::*;
 fn id(n:u32)->Id{Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"),"id").unwrap()}
 fn actor()->Actor{Actor{id:id(1),company:id(2),company_admin:true}}
 fn command()->Command{Command{company_id:id(2),period_id:id(3),request_id:id(4),action:Action::Close,expected_revision:0,reason:"Rekonsiliasi selesai".into(),closed_event_id:None}}
 #[test]fn authority_and_reason_are_required_before_repository(){let mut a=actor();a.company_admin=false;assert_eq!(validate(&a,command()).unwrap_err().code,"forbidden");let mut c=command();c.company_id=id(9);assert_eq!(validate(&actor(),c).unwrap_err().code,"forbidden");for reason in[""," x","x\u{0000}"]{let mut c=command();c.reason=reason.into();assert!(validate(&actor(),c).is_err())}}
 #[test]fn reopening_requires_original_close_and_revision_is_bounded(){let mut c=command();c.action=Action::Reopen;assert!(validate(&actor(),c.clone()).is_err());c.closed_event_id=Some(id(5));assert!(validate(&actor(),c.clone()).is_ok());c.expected_revision=u32::MAX;assert!(validate(&actor(),c).is_err());}
 #[test]fn unknown_client_controls_are_rejected_by_channel_dto(){#[cfg(feature="channel")]for extra in["force","today","journal","fingerprint"]{let mut v=serde_json::json!({"company_id":id(2),"period_id":id(3),"request_id":id(4),"action":"close","expected_revision":0,"reason":"selesai"});v[extra]=serde_json::json!(true);assert!(serde_json::from_value::<Command>(v).is_err())}}
}

#[cfg(all(test,feature="runtime"))]mod reply_tests{
 use super::*;use crate::business::ports::Operation;
 fn id(n:u32)->Id{Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"),"id").unwrap()}
 fn actor()->Actor{Actor{id:id(1),company:id(2),company_admin:true}}
 fn command()->Command{Command{company_id:id(2),period_id:id(3),request_id:id(4),action:Action::Close,expected_revision:0,reason:"Selesai".into(),closed_event_id:None}}
 fn result()->Applied{Applied{receipt:Event{event_id:id(5),period_id:id(3),request_id:Some(id(4)),revision:1,kind:EventKind::Close,previous_event_id:Some(id(6)),before_open:true,after_open:false,start:"2025-01-01".into(),end:"2025-01-31".into(),observed_actor_id:id(1),reason:"Selesai".into(),source_close_id:None,active_close_id:Some(id(5)),evaluation_fingerprint:"a".repeat(64),evaluated_at:"2025-02-01T01:00:00Z".into(),recorded_at:"2025-02-01T01:00:00Z".into()},current:State{period_id:id(3),company_id:id(2),start:"2025-01-01".into(),end:"2025-01-31".into(),open:false,revision:1,closed_event_id:Some(id(5)),legacy_observation:false,timezone:"Asia/Jakarta".into()},replayed:false}}
 struct Repo(Applied);
 impl PeriodRepository for Repo{
 fn state<'a>(&'a self,_:&'a Actor,_:&'a Id)->Operation<'a,State>{Box::pin(async{unreachable!()})}
 fn list<'a>(&'a self,_:&'a Actor,_:u32,_:u32)->Operation<'a,Page<State>>{Box::pin(async{unreachable!()})}
 fn history<'a>(&'a self,_:&'a Actor,_:&'a Id,_:u32,_:u32)->Operation<'a,Page<Event>>{Box::pin(async{unreachable!()})}
 fn preview<'a>(&'a self,_:&'a Actor,_:&'a Id)->Operation<'a,Readiness>{Box::pin(async{unreachable!()})}
 fn apply<'a>(&'a self,_:&'a Actor,_:&'a Validated)->Operation<'a,Applied>{Box::pin(async move{Ok(self.0.clone())})}
 }
 #[tokio::test]async fn old_close_replay_returns_current_reopened_state(){let mut r=result();r.replayed=true;r.current.open=true;r.current.revision=2;r.current.closed_event_id=None;let v=PeriodControl(Repo(r)).apply(&actor(),command()).await.unwrap();assert!(!v.receipt.after_open);assert!(v.current.open);assert!(v.replayed);}
 #[tokio::test]async fn wrong_request_actor_or_current_revision_is_not_a_success(){for n in 0..4{let mut r=result();match n{0=>r.receipt.request_id=Some(id(9)),1=>r.receipt.observed_actor_id=id(9),2=>r.current.revision=0,_=>r.current.company_id=id(9)}assert!(PeriodControl(Repo(r)).apply(&actor(),command()).await.is_err())}}
}

#[cfg(all(test,feature="runtime"))]mod readiness_delta_tests{
 use super::*;use crate::business::models::closing_preview::{Snapshot,Obligation};
 fn id(n:u32)->Id{Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"),"id").unwrap()}
 fn actor()->Actor{Actor{id:id(1),company:id(2),company_admin:true}}
 fn snapshot(module:&str,day:&str)->Snapshot{Snapshot{company_id:id(2),from:"2026-12-01".into(),to:"2026-12-31".into(),cutoff:"2026-12-13".into(),server_business_day:"2026-12-13".into(),page:1,account_page:1,per_page:20,journal_count:2,invalid_journal_count:0,total_accounts:0,total_outstanding:1,inactive_plan_count:0,opening_minor:"0".into(),debit_minor:"70000000".into(),credit_minor:"70000000".into(),ending_minor:"0".into(),accounts:vec![],outstanding:vec![Obligation{company_id:id(2),module:module.into(),document_id:id(3),version:1,ordinal:1,book_date:day.into(),label:"Sumber kanonis".into(),last_kind:Some("perlu_tinjau".into()),reason:"Sumber belum diadopsi".into(),journal_id:Some(id(4)),journal_valid:false,amount_minor:Some("10000000".into()),expected_minor:Some("10000000".into()),attempted_at:None}],snapshot_fingerprint:"a".repeat(64)}}
 fn verify(s:&mut Snapshot)->Result<(),Failure>{super::super::closing_preview::validate_snapshot(&actor(),s,"2026-12-01","2026-12-31",1,1,20)}
 #[test]fn prior_period_source_is_carried_and_future_source_is_not(){let mut s=snapshot("sumber_perbaikan","2026-11-30");verify(&mut s).unwrap();assert_eq!(s.outstanding.len(),1);s.outstanding[0].book_date="2026-12-14".into();verify(&mut s).unwrap();assert!(s.outstanding.is_empty());}
 #[test]fn source_capitalization_journal_is_not_completion_of_adoption(){let mut s=snapshot("sumber_perbaikan","2026-12-12");s.outstanding[0].last_kind=Some("berhasil".into());s.outstanding[0].journal_valid=true;verify(&mut s).unwrap();assert_eq!(s.outstanding.len(),1);}
 #[test]fn component_zero_is_valid_but_failed_cooldown_remains_due(){let mut s=snapshot("aset_penyesuaian","2026-12-12");let r=&mut s.outstanding[0];r.last_kind=Some("nol".into());r.journal_valid=true;r.journal_id=None;r.amount_minor=Some("0".into());r.expected_minor=Some("0".into());s.total_outstanding=0;let mut invalid=s.clone();invalid.total_outstanding=1;invalid.outstanding[0].journal_valid=false;verify(&mut invalid).unwrap();assert_eq!(invalid.outstanding.len(),1);verify(&mut s).unwrap();assert!(s.outstanding.is_empty());let mut s=snapshot("aset_penyesuaian","2026-12-12");s.outstanding[0].last_kind=Some("gagal".into());verify(&mut s).unwrap();assert_eq!(s.outstanding.len(),1);}
 #[test]fn new_module_cannot_hide_foreign_tenant_or_unknown_source(){for module in["sumber_perbaikan","aset_penyesuaian"]{let mut s=snapshot(module,"2026-11-30");s.outstanding[0].company_id=id(9);assert_eq!(verify(&mut s).unwrap_err().code,"forbidden");}let mut s=snapshot("unknown","2026-12-12");assert!(verify(&mut s).is_err());}
 #[test]fn period_readiness_enforces_cutoff_balanced_ledger_and_paging(){for n in 0..4{let mut s=snapshot("sumber_perbaikan","2026-12-12");match n{0=>s.credit_minor="1".into(),1=>s.cutoff="2026-12-31".into(),2=>s.company_id=id(9),_=>s.per_page=100}assert!(verify(&mut s).is_err());}}
}

// Existing scoped runtime gate also compiles these new public62 boundary deltas.
// No workflow or required-check filtering is changed.
#[cfg(test)]mod asset_entry_delta_tests{
 #[test]fn asset_company_and_authority(){super::super::asset_adjustment::tests::command_requires_current_company_and_admin();}
 #[cfg(feature="runtime")]#[test]fn asset_curated_mapping(){crate::persistence::repositories::asset_adjustment::assert_curated_mapping();}
 #[test]fn asset_exact_native_fields(){super::super::asset_adjustment::tests::only_native_fields_and_explicit_reason_are_accepted();}
 #[test]fn asset_partition_is_bounded(){super::super::asset_adjustment::tests::partition_is_bounded_and_complete();}
 #[test]fn asset_history_is_complete(){super::super::asset_adjustment::tests::history_is_complete_ordered_and_own_company();}
 #[test]fn asset_preview_balance(){super::super::asset_adjustment::tests::preview_must_have_complete_balanced_values();}
}
