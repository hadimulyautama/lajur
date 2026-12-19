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
#[derive(Deserialize)]struct StoredSource{value:String,label:String,available_minor:String,approved:bool}
#[derive(Deserialize)]struct StoredOptions{sources:Vec<StoredSource>,loss_accounts:Vec<Account>}
#[derive(Deserialize)]struct StoredPreviewComponent{id:Id,name:String,book:i64,depreciation_label:String}
#[derive(Deserialize)]struct StoredLine{account:String,debit:i64,credit:i64}
#[derive(Deserialize)]struct StoredPreview{fingerprint:String,book_after:i64,components:Vec<StoredPreviewComponent>,lines:Vec<StoredLine>,source_note:String}
impl AssetRepository for Repository{
 fn book<'a>(&'a self,a:&'a Actor,id:&'a Id)->Operation<'a,Book>{Box::pin(async move{let b:StoredBook=self.read(a,id,"buku_penyesuaian",json!({})).await?;Ok(b.into_book(id.clone()))})}
 fn options<'a>(&'a self,a:&'a Actor,id:&'a Id)->Operation<'a,Options>{Box::pin(async move{let v:StoredOptions=self.read(a,id,"sumber_penyesuaian",json!({})).await?;if v.sources.iter().any(|s|!s.approved){return Err(Failure{code:"unavailable",field:String::new(),message:"Sumber biaya belum terverifikasi."})}Ok(Options{sources:v.sources.into_iter().map(|s|Source{value:s.value,label:s.label,available_minor:s.available_minor}).collect(),loss_accounts:v.loss_accounts})})}
 fn preview<'a>(&'a self,a:&'a Actor,p:&'a PreviewRequest)->Operation<'a,Preview>{Box::pin(async move{let v:StoredPreview=self.read(a,&p.acquisition_id,"penyesuaian",json!(p.input)).await?;Ok(Preview{fingerprint:v.fingerprint,book_after_minor:v.book_after.to_string(),components:v.components.into_iter().map(|c|PreviewComponent{id:c.id,name:c.name,book_minor:c.book.to_string(),depreciation_label:c.depreciation_label}).collect(),lines:v.lines.into_iter().map(|l|Line{account:l.account,debit_minor:l.debit.to_string(),credit_minor:l.credit.to_string()}).collect(),source_note:v.source_note})})}
 fn apply<'a>(&'a self,a:&'a Actor,p:&'a Validated)->Operation<'a,Applied>{Box::pin(async move{self.dao.call(&self.identity,&self.guard,a,Rpc::AssetAdjustmentApply,None,json!(p.command())).await})}
}

#[cfg(test)]pub(crate)fn assert_curated_mapping(){
 let raw=json!({"company":"11111111-1111-4111-8111-111111111111","asset":"22222222-1111-4111-8111-111111111111","name":"Fixture","mode":"tanpa","version":0,"cost":10000,"accumulated":0,"book_value":10000,"book_verified":true,"binding":{"principal":"must-not-leak"},"ledger_proof":"internal","components":[{"id":"22222222-1111-4111-8111-111111111111","name":"Fixture","cost":10000,"accumulated":0,"residual":null,"months":null,"start":null,"stop":null,"plan_id":"hidden"}]});
 let b:StoredBook=serde_json::from_value(raw).unwrap();let v=serde_json::to_value(b.into_book(Id::parse("33333333-1111-4111-8111-111111111111","id").unwrap())).unwrap();assert_eq!(v["cost_minor"],"10000");assert!(v.get("binding").is_none());assert!(v.get("ledger_proof").is_none());assert!(v["components"][0].get("plan_id").is_none());
}
