//! No posting capability. Business bounds and evidence validation are server-owned.
use crate::business::{models::{Actor,Failure,closing_preview::*},ports::closing_preview::ClosingRepository,services::input::Day};
fn integrity()->Failure {Failure{code:"unavailable",field:String::new(),message:"Pratinjau belum dapat direkonsiliasi. Tidak ada perubahan buku."}}
pub fn month(period:&str)->Result<(String,String),Failure>{
 let bad=||Failure::invalid("period","Pilih bulan dalam format YYYY-MM.");
 if period.len()!=7||period.as_bytes()[4]!=b'-'{return Err(bad())}
 let y=period[..4].parse::<u32>().map_err(|_|bad())?;let m=period[5..].parse::<u32>().map_err(|_|bad())?;
 if !(1900..=9999).contains(&y)||!(1..=12).contains(&m){return Err(bad())}
 let leap=y%4==0&&(y%100!=0||y%400==0);let end=match m{2=>if leap{29}else{28},4|6|9|11=>30,_=>31};
 let from=format!("{period}-01");let to=format!("{period}-{end:02}");Day::parse(&from,"period")?;Day::parse(&to,"period")?;Ok((from,to))
}
pub fn valid_completion(row:&Obligation)->bool {
 match row.last_kind.as_deref(){
 Some("berhasil")=>["prepaid41","biaya58","aset62","aset_penyesuaian"].contains(&row.module.as_str()) && row.journal_valid && row.journal_id.is_some() && (row.module=="biaya58" || row.amount_minor.as_deref()==row.expected_minor.as_deref()&&row.amount_minor.is_some()),
 Some("nol")=>(row.module=="aset62"||row.module=="aset_penyesuaian"&&row.journal_valid)&&row.journal_id.is_none()&&row.amount_minor.as_deref()==Some("0")&&row.expected_minor.as_deref()==Some("0"),
 _=>false}
}
fn number(s:&str)->Result<i128,Failure>{if s.is_empty()||s.len()>39||!s.bytes().enumerate().all(|(i,c)|c.is_ascii_digit()||(i==0&&c==b'-')){return Err(integrity())}s.parse().map_err(|_|integrity())}
/// Shared accounting-response boundary for monthly preview and stored period readiness.
/// Recognized-but-unadopted sources may originate before the selected period;
/// they remain outstanding until their canonical cutoff evidence clears them.
pub(crate) fn validate_snapshot(actor:&Actor,s:&mut Snapshot,from:&str,to:&str,page:u32,account_page:u32,per_page:u32)->Result<(),Failure>{
 Day::parse(from,"from").map_err(|_|integrity())?;Day::parse(to,"to").map_err(|_|integrity())?;
 if from>to||page==0||account_page==0||![10,20,50,100].contains(&per_page){return Err(integrity())}
  if s.company_id!=actor.company||s.from!=from||s.to!=to||s.page!=page||s.account_page!=account_page||s.per_page!=per_page{return Err(Failure::forbidden())}
  Day::parse(&s.cutoff,"cutoff").map_err(|_|integrity())?;Day::parse(&s.server_business_day,"today").map_err(|_|integrity())?;
  if s.server_business_day.as_str()<from{return Err(Failure::invalid("period","Periode belum dimulai."))}
  if s.cutoff!=std::cmp::min(to.to_owned(),s.server_business_day.clone())||s.invalid_journal_count!=0||s.accounts.len()>per_page as usize||s.outstanding.len()>per_page as usize{return Err(integrity())}
  let opening=number(&s.opening_minor)?;let ending=number(&s.ending_minor)?;let debit=number(&s.debit_minor)?;let credit=number(&s.credit_minor)?;
  if opening!=0||ending!=0||debit<0||debit!=credit{return Err(integrity())}
  for a in &s.accounts {if number(&a.opening_minor)?.checked_add(number(&a.debit_minor)?).and_then(|x|x.checked_sub(number(&a.credit_minor).ok()?))!=Some(number(&a.ending_minor)?)||number(&a.debit_minor)?<0||number(&a.credit_minor)?<0{return Err(integrity())}}
  if s.snapshot_fingerprint.len()!=64||!s.snapshot_fingerprint.bytes().all(|c|c.is_ascii_hexdigit()&&!c.is_ascii_uppercase()){return Err(integrity())}
  for row in &s.outstanding {if row.company_id!=actor.company{return Err(Failure::forbidden())}Day::parse(&row.book_date,"date").map_err(|_|integrity())?;if !["prepaid41","biaya58","aset62","aset_penyesuaian","sumber_perbaikan"].contains(&row.module.as_str())||row.ordinal==0||row.version==0{return Err(integrity())}}
  s.outstanding.retain(|row|(row.module=="sumber_perbaikan"||row.book_date.as_str()>=from)&&row.book_date<=s.cutoff&&!valid_completion(row));
  if s.outstanding.len()as u64>s.total_outstanding{return Err(integrity())}
 Ok(())
}
pub struct ClosingPreview<R>(pub R);
impl<R:ClosingRepository> ClosingPreview<R>{
 pub async fn read(&self,actor:&Actor,q:Query)->Result<Preview,Failure>{
  if actor.company!=q.company||!actor.company_admin{return Err(Failure::forbidden())}
  if q.page==0||q.account_page==0||q.page>1000000||q.account_page>1000000||![10,20,50,100].contains(&q.per_page){return Err(Failure::invalid("page","Pilih halaman dan jumlah10,20,50 atau100."))}
  let(from,to)=month(&q.period)?;let mut s=self.0.snapshot(actor,&q,&from,&to).await?;
  validate_snapshot(actor,&mut s,&from,&to,q.page,q.account_page,q.per_page)?;
  let classification=Classification{operational_verified:0,structural_verified:0,unresolved:s.journal_count,revision:None,state:"UNRESOLVED"};
  let mut limitations=vec!["Skema74 belum mempunyai penanda universal jurnal operasional/penutup. Jurnal yang belum terbukti tetap belum terklasifikasi.","Pratinjau baca-saja; tidak mengunci periode, membuka ulang, membuat jurnal penutup atau memindahkan laba.","Kelengkapan mencakup rencana aktif prepaid, Biaya Berulang dan penyusutan pada tanggal buku dalam periode; bukan heartbeat/antrean eksekusi."];
  if s.inactive_plan_count>0{limitations.push("Ada jadwal Biaya Berulang nonaktif. Riwayat perubahan rencana tetap perlu ditinjau; pratinjau tidak menyatakan seluruh periode lengkap.")}
  Ok(Preview{snapshot:s,classification,closing_available:false,assessment:"preview_only",timezone:"Asia/Jakarta",limitations})
 }
}

#[cfg(all(test,feature="runtime"))]mod tests{
 use super::*;use crate::business::{models::{Id,Actor},ports::Operation};
 use std::sync::{Arc,atomic::{AtomicUsize,Ordering}};
 fn id(n:u32)->Id{Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"),"id").unwrap()}
 fn actor()->Actor{Actor{id:id(1),company:id(2),company_admin:true}}
 fn query()->Query{Query{company:id(2),period:"2026-12".into(),page:1,account_page:1,per_page:20}}
 fn row()->Obligation{Obligation{company_id:id(2),module:"prepaid41".into(),document_id:id(3),version:1,ordinal:1,book_date:"2026-12-20".into(),label:"BDM-2026-1".into(),last_kind:Some("gagal".into()),reason:"periode".into(),journal_id:None,journal_valid:false,amount_minor:Some("0".into()),expected_minor:Some("5000".into()),attempted_at:Some("2026-12-31T23:58:30+07:00".into())}}
 fn snapshot()->Snapshot{Snapshot{company_id:id(2),from:"2026-12-01".into(),to:"2026-12-31".into(),cutoff:"2026-12-31".into(),server_business_day:"2026-12-31".into(),page:1,account_page:1,per_page:20,journal_count:2,invalid_journal_count:0,total_accounts:0,total_outstanding:1,inactive_plan_count:0,opening_minor:"0".into(),debit_minor:"0".into(),credit_minor:"0".into(),ending_minor:"0".into(),accounts:vec![],outstanding:vec![row()],snapshot_fingerprint:"a".repeat(64)}}
 struct Repo{value:Snapshot,calls:Arc<AtomicUsize>}
 impl ClosingRepository for Repo{fn snapshot<'a>(&'a self,_:&'a Actor,_:&'a Query,_:&'a str,_:&'a str)->Operation<'a,Snapshot>{Box::pin(async move{self.calls.fetch_add(1,Ordering::SeqCst);Ok(self.value.clone())})}}
 async fn preview(s:Snapshot)->Result<Preview,Failure>{ClosingPreview(Repo{value:s,calls:Arc::new(AtomicUsize::new(0))}).read(&actor(),query()).await}
 #[test]fn month_bounds_are_exact_and_closed(){assert_eq!(month("2028-02").unwrap(),("2028-02-01".into(),"2028-02-29".into()));for v in["2026-2","2026-13","0000-01","2026-00","2026-12 ","éé-12"]{assert!(month(v).is_err())}}
 #[tokio::test]async fn cooldown_or_ready_queue_cannot_hide_december(){let mut s=snapshot();let mut january=row();january.document_id=id(4);january.book_date="2027-01-20".into();january.last_kind=None;s.outstanding.push(january);let p=preview(s).await.unwrap();assert_eq!(p.snapshot.outstanding.len(),1);assert_eq!(p.snapshot.outstanding[0].document_id,id(3));assert!(!p.closing_available);assert_eq!(p.assessment,"preview_only");}
 #[tokio::test]async fn success_cleans_once_and_read_replay_cannot_post(){let mut s=snapshot();s.total_outstanding=0;s.outstanding[0].last_kind=Some("berhasil".into());s.outstanding[0].journal_id=Some(id(5));s.outstanding[0].journal_valid=true;s.outstanding[0].amount_minor=Some("5000".into());let first=preview(s.clone()).await.unwrap();let again=preview(s).await.unwrap();assert!(first.snapshot.outstanding.is_empty());assert!(again.snapshot.outstanding.is_empty());assert_eq!(first.snapshot.snapshot_fingerprint,again.snapshot.snapshot_fingerprint);}
 #[tokio::test]async fn valid_asset_zero_does_not_require_journal(){let mut s=snapshot();s.total_outstanding=0;let r=&mut s.outstanding[0];r.module="aset62".into();r.last_kind=Some("nol".into());r.amount_minor=Some("0".into());r.expected_minor=Some("0".into());assert!(preview(s).await.unwrap().snapshot.outstanding.is_empty());}
 #[tokio::test]async fn zero_is_not_generic_success_and_journal_must_be_valid(){for kind in["nol","berhasil"]{let mut s=snapshot();s.outstanding[0].last_kind=Some(kind.into());s.outstanding[0].journal_id=Some(id(9));s.outstanding[0].journal_valid=false;assert_eq!(preview(s).await.unwrap().snapshot.outstanding.len(),1);}}
 #[tokio::test]async fn cross_company_and_viewer_denied_before_persistence(){let count=Arc::new(AtomicUsize::new(0));let case=ClosingPreview(Repo{value:snapshot(),calls:count.clone()});let mut a=actor();a.company=id(9);assert_eq!(case.read(&a,query()).await.unwrap_err().code,"forbidden");a=actor();a.company_admin=false;assert_eq!(case.read(&a,query()).await.unwrap_err().code,"forbidden");assert_eq!(count.load(Ordering::SeqCst),0);}
 #[tokio::test]async fn wrong_response_company_never_published(){let mut s=snapshot();s.outstanding[0].company_id=id(8);assert_eq!(preview(s).await.unwrap_err().code,"forbidden");}
 #[tokio::test]async fn unbalanced_ledger_is_not_a_green_preview(){for (d,c)in[("1","0"),("-1","-1"),("1e3","1e3")]{let mut s=snapshot();s.debit_minor=d.into();s.credit_minor=c.into();assert!(preview(s).await.is_err());}let mut s=snapshot();s.invalid_journal_count=1;assert!(preview(s).await.is_err());}
 #[tokio::test]async fn large_minor_totals_are_exact_and_classification_honest(){let mut s=snapshot();s.debit_minor="1000000000000000000000".into();s.credit_minor=s.debit_minor.clone();let p=preview(s).await.unwrap();assert_eq!(p.classification.unresolved,2);assert_eq!(p.classification.operational_verified,0);assert!(p.classification.revision.is_none());}
 #[tokio::test]async fn only_supported_page_sizes_reach_repository(){for size in[0,15,200]{let mut q=query();q.per_page=size;let count=Arc::new(AtomicUsize::new(0));let case=ClosingPreview(Repo{value:snapshot(),calls:count.clone()});assert!(case.read(&actor(),q).await.is_err());assert_eq!(count.load(Ordering::SeqCst),0);}}
}
