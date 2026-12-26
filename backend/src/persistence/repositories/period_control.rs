//! Explicit persistence mapping keeps internal principals/payload out of API replies.
use crate::business::{models::{Actor,Id,Failure,period_control::*},ports::{Operation,period_control::PeriodRepository}};
use crate::persistence::dao::receiving::{Dao,DbIdentity,Rpc,StartGuard};
use serde::Deserialize;
use serde_json::{json,Value};
use std::sync::Arc;
pub struct Repository{dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard}
impl Repository{
 pub(crate)fn new(dao:Arc<Dao>,identity:DbIdentity,guard:StartGuard)->Self{Self{dao,identity,guard}}
 async fn read<T:serde::de::DeserializeOwned>(&self,a:&Actor,kind:&str,p:Value)->Result<T,Failure>{self.dao.call(&self.identity,&self.guard,a,Rpc::PeriodControlRead,Some(kind),p).await}
}
#[derive(Deserialize)]struct StoredEvent{
 id:Id,periode_id:Id,#[serde(default)]permintaan_id:Option<Id>,revisi:u32,aksi:EventKind,sebelumnya:Option<Id>,sebelum_terbuka:bool,sesudah_terbuka:bool,awal:String,akhir:String,pengguna_id:Id,alasan:String,tutup_asal_id:Option<Id>,tutup_aktif_id:Option<Id>,basis_sha256:String,dievaluasi_pada:String,dicatat_pada:String,jurnal_id:Option<Id>
}
impl TryFrom<StoredEvent>for Event{type Error=Failure;fn try_from(v:StoredEvent)->Result<Self,Failure>{
 if v.jurnal_id.is_some(){return Err(Failure{code:"unavailable",field:String::new(),message:"Kontrol periode memiliki jurnal yang tidak sah."})}
 Ok(Event{event_id:v.id,period_id:v.periode_id,request_id:v.permintaan_id,revision:v.revisi,kind:v.aksi,previous_event_id:v.sebelumnya,before_open:v.sebelum_terbuka,after_open:v.sesudah_terbuka,start:v.awal,end:v.akhir,observed_actor_id:v.pengguna_id,reason:v.alasan,source_close_id:v.tutup_asal_id,active_close_id:v.tutup_aktif_id,evaluation_fingerprint:v.basis_sha256,evaluated_at:v.dievaluasi_pada,recorded_at:v.dicatat_pada})}}
#[derive(Deserialize)]struct StoredApplied{receipt:StoredEvent,current:State,replayed:bool}
impl PeriodRepository for Repository{
 fn state<'a>(&'a self,a:&'a Actor,id:&'a Id)->Operation<'a,State>{Box::pin(async move{self.read(a,"state",json!({"period_id":id})).await})}
 fn list<'a>(&'a self,a:&'a Actor,page:u32,size:u32)->Operation<'a,Page<State>>{Box::pin(async move{self.read(a,"list",json!({"page":page,"per_page":size})).await})}
 fn history<'a>(&'a self,a:&'a Actor,id:&'a Id,page:u32,size:u32)->Operation<'a,Page<Event>>{Box::pin(async move{let v:Page<StoredEvent>=self.read(a,"history",json!({"period_id":id,"page":page,"per_page":size})).await?;Ok(Page{page:v.page,per_page:v.per_page,total:v.total,rows:v.rows.into_iter().map(Event::try_from).collect::<Result<_,_>>()?})})}
 fn preview<'a>(&'a self,a:&'a Actor,id:&'a Id)->Operation<'a,Readiness>{Box::pin(async move{self.read(a,"preview",json!({"period_id":id})).await})}
 fn apply<'a>(&'a self,a:&'a Actor,p:&'a Validated)->Operation<'a,Applied>{Box::pin(async move{let raw=self.dao.call::<StoredApplied>(&self.identity,&self.guard,a,Rpc::PeriodControlApply,None,json!(p.command())).await?;Ok(Applied{receipt:raw.receipt.try_into()?,current:raw.current,replayed:raw.replayed})})}
}
