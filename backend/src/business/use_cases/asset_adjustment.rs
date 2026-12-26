//! Boundary/authority checks only. Do not reproduce native valuation or schedules.
use crate::business::{models::{Actor,Id,Failure,asset_adjustment::*},ports::asset_adjustment::AssetRepository,services::input::{Day,text}};
use std::collections::BTreeSet;
fn unavailable()->Failure{Failure{code:"unavailable",field:String::new(),message:"Penyesuaian aset belum dapat diverifikasi. Periksa permintaan yang sama."}}
fn admin(a:&Actor)->Result<(),Failure>{if a.company_admin{Ok(())}else{Err(Failure::forbidden())}}
pub fn input(p:&Input)->Result<(),Failure>{
 let kind=p.get("jenis").map(String::as_str).unwrap_or("");
 let mut fields=vec!["versi","jenis","efektif","alasan","referensi"].into_iter().map(str::to_owned).collect::<BTreeSet<_>>();
 let extra=match kind{"renovasi"=>vec!["komponen","sumber","jumlah","umur","residu","mulai"],"ganti_komponen"=>vec!["komponen","sumber","akun_rugi","baru_id","nama","hasil_pelepasan","jumlah","umur","residu","mulai"],"mulai_komponen"=>vec!["komponen","mulai"],"hentikan_permanen"=>vec!["komponen"],"pisah_komponen"=>{
  let n=p.get("jumlah_komponen").and_then(|s|s.parse::<usize>().ok()).filter(|n|(2..=50).contains(n)).ok_or_else(||Failure::invalid("input.jumlah_komponen","Isi 2 sampai 50 komponen."))?;
  fields.insert("jumlah_komponen".into());for i in 0..n{for k in["id","nama","biaya","akumulasi","residu","umur","mulai"]{fields.insert(format!("c{i}_{k}"));}}vec![]},_=>return Err(Failure::invalid("input.jenis","Pilih tindakan penyesuaian."))};
 fields.extend(extra.into_iter().map(str::to_owned));
 if p.keys().cloned().collect::<BTreeSet<_>>()!=fields{return Err(Failure::invalid("input","Field tidak sesuai tindakan penyesuaian."))}
 for(k,v)in p{if v.chars().count()>2000||v.chars().any(char::is_control){return Err(Failure::invalid(format!("input.{k}"),"Isian terlalu panjang atau tidak sah."))}}
 let version=&p["versi"];if version.parse::<u32>().ok().filter(|n|*n<=999).is_none()||version!=&version.parse::<u32>().unwrap().to_string(){return Err(Failure::invalid("input.versi","Muat ulang versi aset."))}
 Day::parse(&p["efektif"],"input.efektif")?;for k in["alasan","referensi"]{text(&p[k],240,true,&format!("input.{k}"))?}Ok(())
}
pub fn validate(a:&Actor,c:Command)->Result<Validated,Failure>{admin(a)?;if a.company!=c.company_id{return Err(Failure::forbidden())}input(&c.input)?;
 if c.request_id==c.asset_id||!fingerprint(&c.fingerprint){return Err(Failure::invalid("fingerprint","Pratinjau dan identitas permintaan wajib sah."))}Ok(Validated(c))}
fn remaining(v:i128)->String{let raw=(v/100).to_string();let mut whole=String::new();for(i,c)in raw.chars().enumerate(){if i>0&&(raw.len()-i)%3==0{whole.push('.')}whole.push(c)}format!("Sisa Rp{whole},{:02}",v%100)}
fn fingerprint(s:&str)->bool{s.len()==64&&s.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b))}
fn amount(s:&str)->Result<i128,Failure>{if s.is_empty()||s.len()>15||!s.bytes().all(|b|b.is_ascii_digit())||(s.len()>1&&s.starts_with('0')){return Err(unavailable())}s.parse().map_err(|_|unavailable())}
fn book(a:&Actor,id:&Id,b:&Book)->Result<(),Failure>{
 if a.company!=b.company_id{return Err(Failure::forbidden())}
 if &b.acquisition_id!=id||!["dengan","tanpa"].contains(&b.mode.as_str())||b.revision>999||b.components.is_empty()||b.components.len()>50{return Err(unavailable())}
 let cost=amount(&b.cost_minor)?;let accum=amount(&b.accumulated_minor)?;
 if cost-accum!=amount(&b.book_minor)?{return Err(unavailable())}
 let(mut sum_cost,mut sum_accum)=(0,0);let mut seen=BTreeSet::new();for c in &b.components{
  if !seen.insert(c.id.clone()){return Err(unavailable())}let value=amount(&c.cost_minor)?;let used=amount(&c.accumulated_minor)?;
  if used>value||amount(&c.residual_minor)?>value{return Err(unavailable())}sum_cost+=value;sum_accum+=used;
  for d in[&c.start,&c.stop].into_iter().flatten(){Day::parse(d,"date").map_err(|_|unavailable())?;}
 }if sum_cost!=cost||sum_accum!=accum{return Err(unavailable())}Ok(())
}
fn preview(v:&Preview)->Result<(),Failure>{if !fingerprint(&v.fingerprint)||v.components.is_empty()||v.components.len()>50||v.lines.len()>100{return Err(unavailable())}
 let(mut debit,mut credit,mut sum)=(0,0,0);let mut ids=BTreeSet::new();for c in &v.components{if !ids.insert(c.id.clone()){return Err(unavailable())}sum+=amount(&c.book_minor)?}
 for l in &v.lines{debit+=amount(&l.debit_minor)?;credit+=amount(&l.credit_minor)?;if l.account.is_empty(){return Err(unavailable())}}
 if debit!=credit||sum!=amount(&v.book_after_minor)?{return Err(unavailable())}Ok(())}
fn history(a:&Actor,id:&Id,page:u32,size:u32,v:&History)->Result<(),Failure>{
 if a.company!=v.company_id{return Err(Failure::forbidden())}let p=&v.pagination;
 if &v.acquisition_id!=id||(p.page,p.per_page)!=(page,size)||p.total>999||v.items.len()>size as usize{return Err(unavailable())}
 let mut last=p.total.saturating_sub((page-1)*size)+1;
 for i in &v.items{
  // Revisions are numbered without gaps, so a missing row is never shown as complete history.
  if i.revision+1!=last||i.current!=(i.revision==p.total)||!["renovasi","ganti_komponen","pisah_komponen","mulai_komponen","hentikan_permanen"].contains(&i.kind.as_str())||i.used_minor.is_none()&&i.source.is_some(){return Err(unavailable())}
  last=i.revision;amount(&i.book_before_minor)?;amount(&i.book_after_minor)?;if let Some(n)=&i.used_minor{amount(n)?;}for c in &i.created{amount(&c.cost_minor)?;}
  Day::parse(&i.effective,"date").map_err(|_|unavailable())?;if let Some(d)=&i.start{Day::parse(d,"date").map_err(|_|unavailable())?;}
 }if p.more!=(last>1&&!v.items.is_empty()){return Err(unavailable())}Ok(())
}
pub struct AssetAdjustment<R>(pub R);
impl<R:AssetRepository> AssetAdjustment<R>{
 pub async fn book(&self,a:&Actor,id:Id)->Result<Book,Failure>{admin(a)?;let v=self.0.book(a,&id).await?;book(a,&id,&v)?;Ok(v)}
 pub async fn history(&self,a:&Actor,id:Id,page:u32,per_page:u32)->Result<History,Failure>{admin(a)?;if !(1..=100).contains(&page)||![10,20,50,100].contains(&per_page){return Err(Failure::invalid("filter","Halaman atau jumlah per halaman tidak tersedia."))}let v=self.0.history(a,&id,page,per_page).await?;history(a,&id,page,per_page,&v)?;Ok(v)}
 pub async fn options(&self,a:&Actor,id:Id)->Result<Options,Failure>{admin(a)?;let v=self.0.options(a,&id).await?;if v.sources.len()>100||v.loss_accounts.len()>100{return Err(unavailable())}let mut seen=BTreeSet::new();for s in &v.sources{amount(&s.available_minor)?;if !seen.insert(s.value.clone()){return Err(unavailable())}let(j,n)=s.value.split_once(':').ok_or_else(unavailable)?;Id::parse(j,"source").map_err(|_|unavailable())?;if n.parse::<u32>().ok().filter(|n|*n>0&&*n<=10000).is_none(){return Err(unavailable())}}Ok(v)}
 pub async fn choices(&self,a:&Actor,id:Id,kind:&str,q:&str,page:u32)->Result<ChoicePage,Failure>{
  admin(a)?;text(q,160,false,"q")?;if !["sources","loss_accounts"].contains(&kind)||page==0||page>5{return Err(Failure::invalid("filter","Pilihan atau halaman tidak tersedia."))}
  let options=self.options(a,id).await?;let all=if kind=="sources"{options.sources.into_iter().map(|s|{let v=amount(&s.available_minor)?;Ok(Choice{value:s.value,label:s.label,description:remaining(v)})}).collect::<Result<Vec<_>,Failure>>()?}else{options.loss_accounts.into_iter().map(|s|Choice{value:s.code.clone(),label:format!("{} · {}",s.code,s.label),description:String::new()}).collect()};
  let limit_reached=all.len()==100;let needle=q.to_lowercase();let rows=all.into_iter().filter(|c|c.value.to_lowercase().contains(&needle)||c.label.to_lowercase().contains(&needle)).collect::<Vec<_>>();let offset=(page as usize-1)*20;let more=offset+20<rows.len();Ok(ChoicePage{items:rows.into_iter().skip(offset).take(20).collect(),page,more,limit_reached})
 }
 pub async fn preview(&self,a:&Actor,p:PreviewRequest)->Result<Preview,Failure>{admin(a)?;if a.company!=p.company_id{return Err(Failure::forbidden())}input(&p.input)?;let v=self.0.preview(a,&p).await?;preview(&v)?;Ok(v)}
 pub async fn apply(&self,a:&Actor,c:Command)->Result<Applied,Failure>{let p=validate(a,c)?;let v=self.0.apply(a,&p).await?;let c=p.command();if v.company_id!=a.company||v.asset_id!=c.asset_id||v.request_id!=c.request_id{return Err(unavailable())}Ok(v)}
}
#[cfg(test)]pub mod tests{
 use super::*;
 fn sample()->Input{[("versi","0"),("jenis","hentikan_permanen"),("efektif","2026-12-13"),("alasan","Selesai digunakan"),("referensi","Bukti internal"),("komponen","11111111-1111-4111-8111-111111111111")].into_iter().map(|(k,v)|(k.into(),v.into())).collect()}
 pub fn command_requires_current_company_and_admin(){let id=|n|Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"),"id").unwrap();let a=Actor{id:id(1),company:id(2),company_admin:true};let c=Command{company_id:id(2),asset_id:id(3),request_id:id(4),input:sample(),fingerprint:"a".repeat(64)};assert!(validate(&a,c.clone()).is_ok());let mut other=a.clone();other.company=id(9);assert_eq!(validate(&other,c.clone()).unwrap_err().code,"forbidden");other=a.clone();other.company_admin=false;assert_eq!(validate(&other,c.clone()).unwrap_err().code,"forbidden");let mut c=c;c.request_id=c.asset_id.clone();assert!(validate(&a,c).is_err());}
 pub fn only_native_fields_and_explicit_reason_are_accepted(){let p=sample();assert!(input(&p).is_ok());for key in["force","company","journal","today"]{let mut q=p.clone();q.insert(key.into(),"x".into());assert!(input(&q).is_err())}let mut q=p;q.insert("alasan".into(),"".into());assert!(input(&q).is_err())}
 pub fn partition_is_bounded_and_complete(){let mut p=sample();p.insert("jenis".into(),"pisah_komponen".into());p.remove("komponen");p.insert("jumlah_komponen".into(),"51".into());assert!(input(&p).is_err());p.insert("jumlah_komponen".into(),"2".into());assert!(input(&p).is_err());for i in 0..2{for k in["id","nama","biaya","akumulasi","residu","umur","mulai"]{p.insert(format!("c{i}_{k}"),"".into());}}assert!(input(&p).is_ok());}
 pub fn history_is_complete_ordered_and_own_company(){assert_eq!([1_800_000_000,100_000,5].map(remaining),["Sisa Rp18.000.000,00","Sisa Rp1.000,00","Sisa Rp0,05"]);let id=|n|Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"),"id").unwrap();let a=Actor{id:id(1),company:id(2),company_admin:true};
  let item=|n:u32,total:u32|HistoryItem{revision:n,current:n==total,kind:"renovasi".into(),effective:"2026-12-22".into(),recorded_at:"2026-12-22T01:00:00+00:00".into(),reason:"x".into(),reference:"x".into(),start:None,component:None,created:vec![],used_minor:Some("1".into()),source:None,journal:None,book_before_minor:"1".into(),book_after_minor:"2".into()};
  let page=|rows:Vec<u32>,total:u32,page:u32,more:bool|History{company_id:id(2),acquisition_id:id(3),asset_id:id(4),items:rows.into_iter().map(|n|item(n,total)).collect(),pagination:HistoryPagination{page,per_page:10,total,more}};
  assert!(history(&a,&id(3),1,10,&page(vec![3,2,1],3,1,false)).is_ok());assert!(history(&a,&id(3),2,10,&page(vec![2,1],12,2,false)).is_ok());assert!(history(&a,&id(3),1,10,&page(vec![],0,1,false)).is_ok());assert!(history(&a,&id(3),1,10,&page((3..=12).rev().collect(),12,1,true)).is_ok());
  assert!(history(&a,&id(3),1,10,&page(vec![3,1],3,1,false)).is_err());assert!(history(&a,&id(3),1,10,&page(vec![3,2],3,1,false)).is_err());assert!(history(&a,&id(9),1,10,&page(vec![1],1,1,false)).is_err());
  let mut other=page(vec![1],1,1,false);other.company_id=id(9);assert_eq!(history(&a,&id(3),1,10,&other).unwrap_err().code,"forbidden");}
 pub fn preview_must_have_complete_balanced_values(){let id=Id::parse("11111111-1111-4111-8111-111111111111","id").unwrap();let mut p=Preview{fingerprint:"a".repeat(64),book_after_minor:"100".into(),components:vec![PreviewComponent{id,name:"Aset".into(),book_minor:"100".into(),depreciation_label:"Tanpa Penyusutan".into()}],lines:vec![Line{account:"100".into(),debit_minor:"100".into(),credit_minor:"0".into()},Line{account:"200".into(),debit_minor:"0".into(),credit_minor:"100".into()}],source_note:String::new()};assert!(preview(&p).is_ok());p.lines[1].credit_minor="99".into();assert!(preview(&p).is_err());}
}
