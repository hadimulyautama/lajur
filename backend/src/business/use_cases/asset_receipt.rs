//! Boundary checks only: canonical SQL77 owns valuation, date/period and replay.
use crate::business::{models::{Actor,Id,Failure,asset_receipt::*},ports::asset_receipt::AssetReceiptRepository,services::input::{Day,text,minor}};
use std::collections::BTreeSet;
fn unavailable()->Failure{Failure{code:"unavailable",field:String::new(),message:"Pengakuan serah terima belum dapat diverifikasi. Isian tetap; jangan membuat transaksi pengganti."}}
fn fingerprint(v:&str)->bool{v.len()==64&&v.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b))}
pub fn validate(a:&Actor,c:Command,today:Day,writing:bool)->Result<Validated,Failure>{
 crate::business::services::authority::require_company_admin(a,&c.company_id)?;
 if c.request_id==c.document_id||c.request_id==c.receipt_id||c.document_id==c.receipt_id{return Err(Failure::invalid("request_id","Identitas permintaan, dokumen dan penerimaan harus berbeda."))}
 if [c.document_revision,c.receipt_revision,c.defaults_revision].iter().any(|r|!(1..=1_000_000).contains(r)){return Err(Failure::invalid("revision","Muat ulang versi sumber dan pemetaan akun."))}
 if Day::parse(&c.recognized_on,"recognized_on")?>today{return Err(Failure::invalid("recognized_on","Tanggal kejadian tidak boleh di masa depan."))}
 text(&c.reference,240,true,"reference")?;text(&c.unbilled_account,64,true,"unbilled_account")?;
 if c.accounts.is_empty()||c.accounts.len()>40{return Err(Failure::invalid("accounts","Lengkapi satu akun aset untuk setiap baris sumber, maksimal 40."))}
 let mut lines=BTreeSet::new();for b in &c.accounts{if !lines.insert(&b.line_id){return Err(Failure::invalid("accounts","Baris sumber tidak boleh berulang."))}text(&b.asset_account,64,true,"asset_account")?;if b.asset_account==c.unbilled_account{return Err(Failure::invalid("asset_account","Akun aset harus berbeda dari kewajiban belum ditagih."))}}
 if c.fingerprint.as_deref().is_some_and(|f|!fingerprint(f))||writing&&c.fingerprint.is_none(){return Err(Failure::invalid("fingerprint","Periksa dampak resmi sebelum Simpan."))}
 Ok(Validated(c))
}
pub struct AssetReceipt<R>(pub R);
impl<R:AssetReceiptRepository> AssetReceipt<R>{
 pub async fn choices(&self,a:&Actor,id:Id,kind:&str,q:&str,page:u32)->Result<Choices,Failure>{
 crate::business::services::authority::require_company_admin(a,&a.company)?;text(q,160,false,"q")?;
 if !["asset","unbilled"].contains(&kind)||page==0||page>10000{return Err(Failure::invalid("filter","Pilihan akun tidak tersedia."))}
 let c=self.0.choices(a,&id,kind,q,page).await?;if c.page!=page||c.items.len()>20{return Err(unavailable())}let mut seen=BTreeSet::new();for x in &c.items{if x.value.is_empty()||!seen.insert(&x.value){return Err(unavailable())}}Ok(c)}
 pub async fn context(&self,a:&Actor,id:Id)->Result<Context,Failure>{
 crate::business::services::authority::require_company_admin(a,&a.company)?;let c=self.0.context(a,&id).await?;
 if c.company_id!=a.company||c.document_id!=id||c.document_id==c.receipt_id||c.lines.is_empty()||c.lines.len()>40||[c.document_revision,c.receipt_revision,c.defaults_revision].iter().any(|r|!(1..=1_000_000).contains(r)){return Err(unavailable())}
 Day::parse(&c.controlled_on,"controlled_on").map_err(|_|unavailable())?;let mut ids=BTreeSet::new();for l in &c.lines{if !ids.insert(&l.id)||minor(&l.estimate_minor,"estimate_minor").map_err(|_|unavailable())?==0{return Err(unavailable())}}Ok(c)}
 pub async fn preview(&self,a:&Actor,c:Command,today:Day)->Result<Preview,Failure>{let c=validate(a,c,today,false)?;let p=self.0.preview(a,&c).await?;let v=c.command();
 if p.company_id!=a.company||p.document_id!=v.document_id||p.receipt_id!=v.receipt_id||!fingerprint(&p.fingerprint)||p.recognized_on!=v.recognized_on||!(1..=200).contains(&p.asset_count)||p.journal.is_empty()||p.journal.len()>41{return Err(unavailable())}
 let total=minor(&p.total_minor,"total_minor").map_err(|_|unavailable())?;let(mut dr,mut cr)=(0u64,0u64);for l in &p.journal{dr=dr.checked_add(minor(&l.debit_minor,"debit_minor").map_err(|_|unavailable())?).ok_or_else(unavailable)?;cr=cr.checked_add(minor(&l.credit_minor,"credit_minor").map_err(|_|unavailable())?).ok_or_else(unavailable)?;if l.account.is_empty(){return Err(unavailable())}}
 if total==0||dr!=total||cr!=total{return Err(unavailable())}Ok(p)}
 pub async fn apply(&self,a:&Actor,c:Command,today:Day)->Result<Applied,Failure>{let c=validate(a,c,today,true)?;let p=self.0.apply(a,&c).await?;let v=c.command();if p.company_id!=a.company||p.document_id!=v.document_id||p.receipt_id!=v.receipt_id||p.request_id!=v.request_id{return Err(unavailable())}Ok(p)}
}
#[cfg(test)]mod tests{use super::*;
 fn id(n:u8)->Id{Id::parse(&format!("00000000-0000-4000-8000-{n:012}"),"id").unwrap()}
 fn actor()->Actor{Actor{id:id(1),company:id(2),company_admin:true}}
 fn command()->Command{Command{kind:Kind::AssetReceiptRecognition,company_id:id(2),request_id:id(3),document_id:id(4),receipt_id:id(5),document_revision:1,receipt_revision:1,defaults_revision:1,recognized_on:"2026-12-25".into(),unbilled_account:"2190".into(),accounts:vec![AccountBinding{line_id:id(6),asset_account:"1500".into()}],reference:"Review serah terima nyata".into(),fingerprint:Some("a".repeat(64))}}
 fn today()->Day{Day::parse("2026-12-25","today").unwrap()}
 #[test]fn receipt_boundary_requires_actual_company_versions_and_unique_source(){assert!(validate(&actor(),command(),today(),true).is_ok());let mut a=actor();a.company=id(9);assert_eq!(validate(&a,command(),today(),true).unwrap_err().code,"forbidden");let mut c=command();c.receipt_id=c.document_id.clone();assert!(validate(&actor(),c,today(),true).is_err());let mut c=command();c.defaults_revision=0;assert!(validate(&actor(),c,today(),true).is_err());let mut c=command();c.accounts.push(c.accounts[0].clone());assert!(validate(&actor(),c,today(),true).is_err());}
 #[test]fn receipt_write_needs_preview_real_date_and_distinct_accounts(){let mut c=command();c.fingerprint=None;assert!(validate(&actor(),c.clone(),today(),false).is_ok());assert!(validate(&actor(),c,today(),true).is_err());let mut c=command();c.recognized_on="2026-12-26".into();assert!(validate(&actor(),c,today(),true).is_err());let mut c=command();c.accounts[0].asset_account=c.unbilled_account.clone();assert!(validate(&actor(),c,today(),true).is_err());}
 #[cfg(feature="channel")]#[test]fn receipt_codec_rejects_injected_price_journal_actor_and_depreciation(){for key in["actor_id","price_minor","journal","activate_depreciation","invoice_id"]{let mut raw=serde_json::to_value(command()).unwrap();raw[key]=serde_json::json!("injected");assert!(serde_json::from_value::<Command>(raw).is_err());}}
}
