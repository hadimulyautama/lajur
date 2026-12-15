//! Server-owned bounds and independent conservation checks. No posting API.
use std::collections::BTreeSet;
use crate::business::{models::{Actor,Failure,canonical_reports::*},ports::canonical_reports::ReportsRepository,services::input::Day};
fn integrity()->Failure{Failure{code:"unavailable",field:String::new(),message:"Laporan belum dapat direkonsiliasi. Angka tidak diganti dengan perkiraan."}}
fn money(s:&str)->Result<i128,Failure>{let n=s.parse::<i128>().map_err(|_|integrity())?;if n.to_string()!=s{return Err(integrity())}Ok(n)}
fn add(a:i128,b:i128)->Result<i128,Failure>{a.checked_add(b).ok_or_else(integrity)}
fn sub(a:i128,b:i128)->Result<i128,Failure>{a.checked_sub(b).ok_or_else(integrity)}
fn nonnegative(s:&str)->Result<i128,Failure>{let n=money(s)?;if n<0{return Err(integrity())}Ok(n)}
fn category(s:&str)->bool{["operating","investing","financing","unmapped","internal"].contains(&s)}
fn validate(a:&Actor,q:&Query,s:&Snapshot)->Result<(i128,i128,i128),Failure>{
 if s.company_id!=a.company||s.kind!=q.kind||s.from!=q.from||s.requested_to!=q.to||s.q!=q.q||s.page!=q.page||s.per_page!=q.per_page{return Err(Failure::forbidden())}
 let today=Day::parse(&s.server_business_day,"today").map_err(|_|integrity())?;let from=Day::parse(&s.from,"from")?;
 Day::parse(&s.cutoff,"cutoff").map_err(|_|integrity())?;
 if from>today||s.cutoff!=std::cmp::min(s.requested_to.clone(),s.server_business_day.clone())||s.timezone!="Asia/Jakarta"||s.invalid_journal_count!=0{return Err(integrity())}
 if s.snapshot_fingerprint.len()!=64||!s.snapshot_fingerprint.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b)){return Err(integrity())}
 let b=&s.balance;let d=nonnegative(&b.debit_minor)?;let k=nonnegative(&b.credit_minor)?;
 let equity=add(money(&b.equity_accounts_minor)?,money(&b.result_accounts_minor)?)?;let diff=sub(sub(money(&b.assets_minor)?,money(&b.liabilities_minor)?)?,equity)?;
 if d!=k||diff!=0||b.rows.len()>q.per_page as usize||b.rows.len()as u64>b.total||s.cash.rows.len()>q.per_page as usize||s.cash.rows.len()as u64>s.cash.total{return Err(integrity())}
 let mut codes=BTreeSet::new();for r in &b.rows{money(&r.amount_minor)?;if !codes.insert(&r.code)||r.code.is_empty()||r.name.is_empty()||!["aset","liabilitas","ekuitas","pendapatan","beban"].contains(&r.category.as_str()){return Err(integrity())}}
 let c=&s.cash;let(mut debit,mut credit)=(0,0);let mut categories=BTreeSet::new();
 for g in &c.groups{if !category(&g.category)||!categories.insert(&g.category){return Err(integrity())}let d=nonnegative(&g.debit_minor)?;let k=nonnegative(&g.credit_minor)?;if g.category=="internal"&&d!=k{return Err(integrity())}debit=add(debit,d)?;credit=add(credit,k)?;}
 if debit!=nonnegative(&c.observed_debit_minor)?||credit!=nonnegative(&c.observed_credit_minor)?{return Err(integrity())}
 let cash_diff=sub(add(money(&c.opening_minor)?,sub(debit,credit)?)?,money(&c.closing_minor)?)?;if cash_diff!=0||q.kind=="cash"&&!s.cash_root_present{return Err(integrity())}
 let mut ids=BTreeSet::new();for r in &c.rows{let day=Day::parse(&r.date,"date").map_err(|_|integrity())?;let cutoff=Day::parse(&s.cutoff,"cutoff")?;if day<from||day>cutoff||!category(&r.category)||!ids.insert((r.journal_id.clone(),r.category.clone(),r.reason.clone())){return Err(integrity())}nonnegative(&r.debit_minor)?;nonnegative(&r.credit_minor)?;}
 Ok((equity,diff,cash_diff))
}
pub struct CanonicalReports<R>(pub R);
impl<R:ReportsRepository> CanonicalReports<R>{pub async fn read(&self,a:&Actor,q:Query)->Result<Report,Failure>{
 if a.company!=q.company||!a.company_admin{return Err(Failure::forbidden())}
 let from=Day::parse(&q.from,"from")?;let to=Day::parse(&q.to,"to")?;
 if from>to||!["balance","cash"].contains(&q.kind.as_str())||q.q.chars().count()>160||q.q.chars().any(char::is_control)||q.page==0||q.page>1000000||![10,20,50,100].contains(&q.per_page){return Err(Failure::invalid("filter","Periksa tanggal, pencarian dan ukuran halaman10,20,50 atau100."))}
 let s=self.0.snapshot(a,&q).await?;let(equity,bd,cd)=validate(a,&q,&s)?;
 let complete=s.cash.unmapped_journals==0;
 Ok(Report{snapshot:s,equity_total_minor:equity.to_string(),balance_difference_minor:bd.to_string(),cash_difference_minor:cd.to_string(),cash_classification_complete:complete,
 limitations:vec!["Neraca mencakup jurnal terposting sampai cutoff. Saldo akun hasil kumulatif dipisahkan; bukan klaim laba operasional terverifikasi.","Arus kas dikelompokkan hanya bila sumber historis dan kaki kas sesuai. Baris belum terbukti tetap Belum terklasifikasi; tidak dipaksa ke pendanaan.","Transfer internal ditampilkan untuk penelusuran dan tidak menambah arus kas neto. Kunci/buka periode tidak membuat jurnal penutup."]})
}}
#[cfg(all(test,feature="runtime"))]mod tests;
