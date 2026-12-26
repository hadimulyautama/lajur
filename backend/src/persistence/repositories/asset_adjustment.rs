//! Curated mapping: never serialize native bindings, principals, plans or proofs.
use crate::business::{models::{Actor,Id,Failure,asset_adjustment::*},ports::{Operation,asset_adjustment::AssetRepository}};
use crate::persistence::dao::receiving::{Dao,DbIdentity,Rpc,StartGuard};
use serde::Deserialize;use serde_json::{json,Value};use std::sync::Arc;
pub struct Repository{dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard}
impl Repository{pub(crate)fn new(dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard)->Self{Self{dao,identity,guard}}
 async fn read<T:serde::de::DeserializeOwned>(&self,a:&Actor,id:&Id,kind:&str,input:Value)->Result<T,Failure>{self.dao.call(&self.identity,&self.guard,a,Rpc::AssetAdjustmentRead,Some(kind),json!({"acquisition_id":id,"input":input})).await}}
#[derive(Deserialize)]struct StoredComponent{id:Id,name:String,cost:i64,accumulated:i64,residual:Option<i64>,months:Option<u32>,start:Option<String>,stop:Option<String>}
#[derive(Deserialize)]struct StoredBook{company:Id,asset:Id,name:String,mode:String,version:u32,cost:i64,accumulated:i64,book_value:i64,book_verified:bool,components:Vec<StoredComponent>}
impl StoredBook{fn into_book(self,id:Id)->Book{Book{company_id:self.company,acquisition_id:id,asset_id:self.asset,name:self.name,mode:self.mode,revision:self.version,cost_minor:self.cost.to_string(),accumulated_minor:self.accumulated.to_string(),book_minor:self.book_value.to_string(),verified:self.book_verified,components:self.components.into_iter().map(|c|Component{id:c.id,name:c.name,cost_minor:c.cost.to_string(),accumulated_minor:c.accumulated.to_string(),residual_minor:c.residual.unwrap_or(0).to_string(),months:c.months,start:c.start,stop:c.stop}).collect()}}}
#[derive(Deserialize)]struct StoredSource{value:String,label:String,number:Option<String>,available_minor:String,approved:bool}
#[derive(Deserialize)]struct StoredOptions{sources:Vec<StoredSource>,loss_accounts:Vec<Account>}
#[derive(Deserialize)]struct StoredPreviewComponent{id:Id,name:String,book:i64,depreciation_label:String}
#[derive(Deserialize)]struct StoredLine{account:String,debit:i64,credit:i64}
#[derive(Deserialize)]struct StoredPreview{fingerprint:String,book_after:i64,components:Vec<StoredPreviewComponent>,lines:Vec<StoredLine>,source_note:String}
#[derive(Deserialize)]struct StoredCreated{name:String,cost:i64}
#[derive(Deserialize)]struct StoredHistoryItem{revision:u32,kind:String,effective:String,recorded_at:String,reason:String,reference:String,start:Option<String>,component:Option<String>,created:Vec<StoredCreated>,used:Option<i64>,source:Option<HistorySource>,journal:Option<String>,cost_before:i64,accumulated_before:i64,cost_after:i64,accumulated_after:i64}
#[derive(Deserialize)]struct StoredHistory{company:Id,asset:Id,total:u32,items:Vec<StoredHistoryItem>}
impl StoredHistory{fn into_history(self,id:Id,page:u32,per_page:u32)->History{let total=self.total;History{company_id:self.company,acquisition_id:id,asset_id:self.asset,pagination:HistoryPagination{page,per_page,total,more:page*per_page<total},items:self.items.into_iter().map(|i|HistoryItem{revision:i.revision,current:i.revision==total,kind:i.kind,effective:i.effective,recorded_at:i.recorded_at,reason:i.reason,reference:i.reference,start:i.start,component:i.component,created:i.created.into_iter().map(|c|Created{name:c.name,cost_minor:c.cost.to_string()}).collect(),used_minor:i.used.map(|n|n.to_string()),source:i.source,journal:i.journal,book_before_minor:(i.cost_before-i.accumulated_before).to_string(),book_after_minor:(i.cost_after-i.accumulated_after).to_string()}).collect()}}}
/// The Purchase number is the label. Sources of one Purchase stay distinguishable.
fn named(rows:Vec<StoredSource>)->Vec<Source>{let numbers=rows.iter().map(|s|s.number.clone()).collect::<Vec<_>>();
 rows.into_iter().enumerate().map(|(i,s)|{let label=match s.number{None=>s.label,Some(n)=>{let same=|x:&&Option<String>|x.as_deref()==Some(n.as_str());if numbers.iter().filter(same).count()>1{format!("{n} · sumber {}",numbers[..=i].iter().filter(same).count())}else{n}}};Source{value:s.value,label,available_minor:s.available_minor}}).collect()}
impl AssetRepository for Repository{
 fn history<'a>(&'a self,a:&'a Actor,id:&'a Id,page:u32,per_page:u32)->Operation<'a,History>{Box::pin(async move{let v:StoredHistory=self.read(a,id,crate::persistence::dao::asset_adjustment::HISTORY,json!({"page":page,"per_page":per_page})).await?;Ok(v.into_history(id.clone(),page,per_page))})}
 fn book<'a>(&'a self,a:&'a Actor,id:&'a Id)->Operation<'a,Book>{Box::pin(async move{let b:StoredBook=self.read(a,id,"buku_penyesuaian",json!({})).await?;Ok(b.into_book(id.clone()))})}
 fn options<'a>(&'a self,a:&'a Actor,id:&'a Id)->Operation<'a,Options>{Box::pin(async move{let v:StoredOptions=self.read(a,id,crate::persistence::dao::asset_adjustment::OPTIONS,json!({})).await?;if v.sources.iter().any(|s|!s.approved){return Err(Failure{code:"unavailable",field:String::new(),message:"Sumber biaya belum terverifikasi."})}Ok(Options{sources:named(v.sources),loss_accounts:v.loss_accounts})})}
 fn preview<'a>(&'a self,a:&'a Actor,p:&'a PreviewRequest)->Operation<'a,Preview>{Box::pin(async move{let v:StoredPreview=self.read(a,&p.acquisition_id,"penyesuaian",json!(p.input)).await?;Ok(Preview{fingerprint:v.fingerprint,book_after_minor:v.book_after.to_string(),components:v.components.into_iter().map(|c|PreviewComponent{id:c.id,name:c.name,book_minor:c.book.to_string(),depreciation_label:c.depreciation_label}).collect(),lines:v.lines.into_iter().map(|l|Line{account:l.account,debit_minor:l.debit.to_string(),credit_minor:l.credit.to_string()}).collect(),source_note:v.source_note})})}
 fn apply<'a>(&'a self,a:&'a Actor,p:&'a Validated)->Operation<'a,Applied>{Box::pin(async move{self.dao.call(&self.identity,&self.guard,a,Rpc::AssetAdjustmentApply,None,json!(p.command())).await})}
}

#[cfg(test)]pub(crate)fn assert_curated_mapping(){
 let row=|v:&str,n:Option<&str>|StoredSource{value:v.into(),label:"Pembelian lama".into(),number:n.map(str::to_owned),available_minor:"1".into(),approved:true};
 let v=named(vec![row("a:1",Some("PA-1")),row("b:1",Some("PA-2")),row("c:1",Some("PA-1")),row("d:1",None)]);
 assert_eq!(v.iter().map(|s|(s.value.as_str(),s.label.as_str())).collect::<Vec<_>>(),[("a:1","PA-1 · sumber 1"),("b:1","PA-2"),("c:1","PA-1 · sumber 2"),("d:1","Pembelian lama")]);
 let raw=json!({"company":"11111111-1111-4111-8111-111111111111","asset":"22222222-1111-4111-8111-111111111111","name":"Fixture","mode":"tanpa","version":0,"cost":10000,"accumulated":0,"book_value":10000,"book_verified":true,"binding":{"principal":"must-not-leak"},"ledger_proof":"internal","components":[{"id":"22222222-1111-4111-8111-111111111111","name":"Fixture","cost":10000,"accumulated":0,"residual":null,"months":null,"start":null,"stop":null,"plan_id":"hidden"}]});
 let b:StoredBook=serde_json::from_value(raw).unwrap();let v=serde_json::to_value(b.into_book(Id::parse("33333333-1111-4111-8111-111111111111","id").unwrap())).unwrap();assert_eq!(v["cost_minor"],"10000");assert!(v.get("binding").is_none());assert!(v.get("ledger_proof").is_none());assert!(v["components"][0].get("plan_id").is_none());
}
