use crate::business::{models::{Actor,Failure,advances::*,purchasing::{Action,Applied}},ports::advances::AdvancesRepository,services::input::{Day,minor,text}};
use std::collections::BTreeSet;
pub struct Advances<R>{repository:R}
impl<R:AdvancesRepository> Advances<R>{
 pub fn new(repository:R)->Self{Self{repository}}
 pub async fn preview(&self,actor:&Actor,p:Command,today:Day)->Result<Preview,Failure>{let p=validate(actor,p,today,false)?;self.repository.preview(actor,&p).await}
 pub async fn apply(&self,actor:&Actor,p:Command,today:Day)->Result<Applied,Failure>{let p=validate(actor,p,today,true)?;self.repository.apply(actor,&p).await}
 pub async fn cancel(&self,actor:&Actor,p:Command,today:Day)->Result<Outcome,Failure>{let p=validate(actor,p,today,true)?;self.repository.cancel(actor,&p).await}
 pub async fn read(&self,actor:&Actor,q:ReadQuery)->Result<ReadReply,Failure>{let q=validate_read(actor,q)?;self.repository.read(actor,&q).await}
}
/// Boundary checks only. Repository rechecks source versions, balances, account
/// roles, periods and journal/bridge consistency under canonical locks.
pub fn validate(actor:&Actor,p:Command,today:Day,writing:bool)->Result<Validated,Failure>{
 if !actor.company_admin||actor.company!=p.company_id{return Err(Failure::forbidden())}
 if p.revision>1_000_000||(p.action==Action::Create)!=(p.revision==0){return Err(Failure::invalid("revision","Versi dokumen tidak sesuai."))}
 let ids=[&p.request_id,&p.event_id,&p.document_id];
 if ids.into_iter().collect::<BTreeSet<_>>().len()!=3{return Err(Failure::invalid("request_id","Identitas permintaan dan dokumen harus berbeda."))}
 text(&p.reason,240,p.action!=Action::Create,"reason")?;
 let sources=[Some(&p.source.order),p.source.advance.as_ref(),p.source.invoice.as_ref()];
 for r in sources.into_iter().flatten(){
  if r.revision==0||r.revision>1_000_000||ids.contains(&&r.document_id)||ids.contains(&&r.version_id){return Err(Failure::invalid("source","Versi sumber tidak sesuai."))}
 }
 if(p.kind==Kind::Advance)&&(p.source.advance.is_some()||p.source.invoice.is_some())
 ||(p.kind==Kind::Allocation)&&(p.source.advance.is_none()||p.source.invoice.is_none()){
  return Err(Failure::invalid("source","Pilih sumber DP dan tagihan dari Pesanan yang sama."))
 }
 if let Some(fp)=p.fingerprint.as_ref(){if fp.len()!=64||!fp.bytes().all(|v|v.is_ascii_digit()||(b'a'..=b'f').contains(&v)){return Err(Failure::invalid("fingerprint","Periksa dampak terbaru."))}}
 if writing&&p.fingerprint.is_none(){return Err(Failure::invalid("fingerprint","Periksa dampak terbaru sebelum Simpan."))}
 if p.action==Action::Delete{
  if p.input.is_some(){return Err(Failure::invalid("input","Hapus memakai catatan yang tersimpan."))}
 }else{
  let input=p.input.as_ref().ok_or_else(||Failure::invalid("input","Lengkapi isian transaksi."))?;
  if matches!((p.kind,input),(Kind::Advance,Input::Allocation(_))|(Kind::Allocation,Input::Advance(_))){return Err(Failure::invalid("input","Jenis isian DP tidak sesuai."))}
  if Day::parse(input.date(),"input.date")?>today{return Err(Failure::invalid("input.date","Tanggal tidak boleh di masa depan."))}
  let amount=minor(input.amount(),"input.amount_minor")?;
  if amount==0||amount>100_000_000_000_000{return Err(Failure::invalid("input.amount_minor","Jumlah harus lebih dari nol."))}
  text(input.reference(),240,true,"input.reference")?;
  if let Input::Advance(v)=input{text(&v.cash_account,240,true,"input.cash_account")?;text(&v.advance_account,240,true,"input.advance_account")?;if v.cash_account==v.advance_account{return Err(Failure::invalid("input.advance_account","Akun kas dan uang muka harus berbeda."))}}
 }
 Ok(Validated(p))
}
pub fn validate_read(actor:&Actor,q:ReadQuery)->Result<ValidatedRead,Failure>{
 if !actor.company_admin||actor.company!=q.company{return Err(Failure::forbidden())}
 if q.page==0||q.page>100_000||![10,20,50,100].contains(&q.per_page){return Err(Failure::invalid("page","Pilih jumlah 10, 20, 50 atau 100 per halaman."))}
 text(&q.q,120,false,"q")?;
 if matches!(q.kind,ReadKind::Order|ReadKind::Documents|ReadKind::Invoices)&&q.order_id.is_none(){return Err(Failure::invalid("order_id","Pilih Pemesanan sumber."))}
 if matches!(q.kind,ReadKind::Detail|ReadKind::History|ReadKind::Invoice|ReadKind::Request)&&q.id.is_none(){return Err(Failure::invalid("id","Identitas dokumen wajib."))}
 if q.kind==ReadKind::Accounts&&q.account_kind.is_none(){return Err(Failure::invalid("account_kind","Pilih jenis akun."))}
 Ok(ValidatedRead(q))
}

#[cfg(test)]mod tests{
 use super::*;use crate::business::models::Id;
 fn id(n:u32)->Id{Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"),"id").unwrap()}
 fn actor()->Actor{Actor{id:id(1),company:id(2),company_admin:true}}
 fn reference(n:u32)->SourceRef{SourceRef{document_id:id(n),version_id:id(n+1),revision:1}}
 fn command()->Command{Command{company_id:id(2),request_id:id(3),event_id:id(4),document_id:id(5),revision:0,kind:Kind::Advance,action:Action::Create,source:Source{order:reference(10),advance:None,invoice:None},reason:String::new(),fingerprint:None,input:Some(Input::Advance(AdvanceInput{date:"2026-12-01".into(),amount_minor:"2000000000".into(),cash_account:"1110".into(),advance_account:"P86_DP".into(),reference:"DP pemasok".into()}))}}
 fn today()->Day{Day::parse("2026-12-09","today").unwrap()}
 #[test]fn valid_advance_and_source_bound_allocation(){
  assert!(validate(&actor(),command(),today(),false).is_ok());
  let mut p=command();p.kind=Kind::Allocation;p.source.advance=Some(reference(20));p.source.invoice=Some(reference(30));p.input=Some(Input::Allocation(AllocationInput{date:"2026-12-01".into(),amount_minor:"1".into(),reference:"Alokasi".into()}));assert!(validate(&actor(),p,today(),false).is_ok());
 }
 #[test]fn only_current_company_admin_may_enter(){let mut a=actor();a.company_admin=false;assert_eq!(validate(&a,command(),today(),false).unwrap_err().code,"forbidden");a=actor();a.company=id(99);assert_eq!(validate(&a,command(),today(),false).unwrap_err().code,"forbidden")}
 #[test]fn minor_amount_bounds_match_canonical_sql(){for raw in["0","-1","1.1","1e3","01","100000000000001"]{let mut p=command();if let Some(Input::Advance(v))=&mut p.input{v.amount_minor=raw.into()}assert!(validate(&actor(),p,today(),false).is_err(),"{raw}");}for raw in["1","100000000000000"]{let mut p=command();if let Some(Input::Advance(v))=&mut p.input{v.amount_minor=raw.into()}assert!(validate(&actor(),p,today(),false).is_ok());}}
 #[test]fn future_and_impossible_days_rejected(){for day in["2026-12-10","2026-02-29","2026-04-31"]{let mut p=command();if let Some(Input::Advance(v))=&mut p.input{v.date=day.into()}assert!(validate(&actor(),p,today(),false).is_err());}}
 #[test]fn writing_requires_current_preview(){assert!(validate(&actor(),command(),today(),true).is_err());let mut p=command();p.fingerprint=Some("a".repeat(64));assert!(validate(&actor(),p,today(),true).is_ok());}
 #[test]fn source_roles_and_body_must_match_kind(){let mut p=command();p.source.advance=Some(reference(20));assert!(validate(&actor(),p,today(),false).is_err());let mut p=command();p.kind=Kind::Allocation;assert!(validate(&actor(),p,today(),false).is_err());let mut p=command();p.input=Some(Input::Allocation(AllocationInput{date:"2026-12-01".into(),amount_minor:"1".into(),reference:"Salah jenis".into()}));assert!(validate(&actor(),p,today(),false).is_err());}
 #[test]fn replay_identity_and_source_collision_rejected(){let mut p=command();p.event_id=p.request_id.clone();assert!(validate(&actor(),p,today(),false).is_err());let mut p=command();p.source.order.document_id=p.document_id.clone();assert!(validate(&actor(),p,today(),false).is_err());}
 #[test]fn correction_requires_reason_and_explicit_revision(){let mut p=command();p.action=Action::Update;p.revision=1;assert!(validate(&actor(),p.clone(),today(),false).is_err());p.reason="Nominal salah ketik".into();assert!(validate(&actor(),p,today(),false).is_ok());}
 #[test]fn delete_uses_stored_facts_and_has_no_new_input(){let mut p=command();p.action=Action::Delete;p.revision=1;p.reason="Transaksi tidak ada".into();assert!(validate(&actor(),p.clone(),today(),false).is_err());p.input=None;assert!(validate(&actor(),p,today(),false).is_ok());}
 #[test]fn account_roles_cannot_be_identical(){let mut p=command();if let Some(Input::Advance(v))=&mut p.input{v.advance_account=v.cash_account.clone()}assert!(validate(&actor(),p,today(),false).is_err());}
 fn query()->ReadQuery{ReadQuery{company:id(2),kind:ReadKind::Documents,id:None,order_id:Some(id(10)),document_kind:None,account_kind:None,q:String::new(),page:1,per_page:20}}
 #[test]fn lists_are_bounded_to_requested_page_size(){for size in[10,20,50,100]{let mut q=query();q.per_page=size;assert!(validate_read(&actor(),q).is_ok());}for size in[0,1,19,200,10000]{let mut q=query();q.per_page=size;assert!(validate_read(&actor(),q).is_err());}}
 #[test]fn read_requires_real_source_and_valid_page(){let mut q=query();q.order_id=None;assert!(validate_read(&actor(),q).is_err());let mut q=query();q.page=0;assert!(validate_read(&actor(),q).is_err());let mut q=query();q.kind=ReadKind::Accounts;assert!(validate_read(&actor(),q).is_err());let mut q=query();q.company=id(99);assert_eq!(validate_read(&actor(),q).unwrap_err().code,"forbidden");}
}
