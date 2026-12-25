//! Structural validation only; no balance/default-account or posting decisions.
use crate::business::{
    models::{Actor,Failure,Id,purchasing::{Action,Applied},advances::Outcome,direct_goods_money::*},
    ports::direct_goods_money::DirectGoodsMoneyRepository,
    services::{financial_envelope::{self,Identity},input::{Day,minor,text}},
};
pub struct DirectGoodsMoney<R>{repository:R}
impl<R:DirectGoodsMoneyRepository> DirectGoodsMoney<R> {
    pub fn new(repository:R)->Self{Self{repository}}
    pub async fn read(&self,actor:&Actor,q:ReadQuery)->Result<ReadReply,Failure>{
        let q=validate_read(actor,q)?;self.repository.read(actor,&q).await
    }
    pub async fn preview(&self,actor:&Actor,p:Command,today:Day)->Result<Preview,Failure>{
        let p=validate(actor,p,today,false)?;self.repository.preview(actor,&p).await
    }
    pub async fn apply(&self,actor:&Actor,p:Command,today:Day)->Result<Applied,Failure>{
        let p=validate(actor,p,today,true)?;self.repository.apply(actor,&p).await
    }
    pub async fn cancel(&self,actor:&Actor,p:Command,today:Day)->Result<Outcome,Failure>{
        let p=validate(actor,p,today,true)?;self.repository.cancel(actor,&p).await
    }
}
fn source(id:&Id,owned:[&Id;3],field:&str)->Result<(),Failure>{
    if owned.contains(&id){return Err(Failure::invalid(field,"Identitas sumber tidak boleh memakai identitas transaksi baru."))}
    Ok(())
}
fn revision(value:u32,field:&str)->Result<(),Failure>{
    if !(1..=1_000_000).contains(&value){return Err(Failure::invalid(field,"Gunakan versi sumber yang sah."))}
    Ok(())
}
pub fn validate(actor:&Actor,p:Command,today:Day,writing:bool)->Result<Validated,Failure>{
    financial_envelope::validate_identity(actor,Identity{company:&p.company_id,request:&p.request_id,
        event:&p.event_id,document:&p.document_id,revision:p.revision,action:p.action,reason:&p.reason})?;
    financial_envelope::validate_fingerprint(p.fingerprint.as_deref(),writing)?;
    if p.action!=Action::Create || p.revision!=0 {
        return Err(Failure::invalid("action","DP langsung dan alokasi memakai transaksi baru; histori tidak ditulis ulang."))
    }
    if !matches!((p.kind,&p.input),(Kind::DirectGoodsAdvance,Input::Advance(_))|(Kind::DirectGoodsAllocation,Input::Allocation(_))){
        return Err(Failure::invalid("input","Jenis isian tidak sesuai dengan transaksi."))
    }
    if Day::parse(p.input.date(),"input.date")?>today {
        return Err(Failure::invalid("input.date","Tanggal tidak boleh di masa depan."))
    }
    let amount=minor(p.input.amount(),"input.amount_minor")?;
    if amount==0 || amount>100_000_000_000_000{
        return Err(Failure::invalid("input.amount_minor","Jumlah harus positif dan tidak melampaui batas jurnal."))
    }
    text(p.input.reference(),240,true,"input.reference")?;
    let owned=[&p.request_id,&p.event_id,&p.document_id];
    match &p.input {
        Input::Advance(v)=>{
            source(&v.supplier_id,owned,"input.supplier_id")?;
            text(&v.cash_account,240,true,"input.cash_account")?;
            revision(v.default_revision,"input.default_revision")?;
        }
        Input::Allocation(v)=>{
            for (id,field) in [(&v.advance.document_id,"input.advance.document_id"),
                (&v.advance.version_id,"input.advance.version_id"),(&v.invoice.document_id,"input.invoice.document_id"),
                (&v.invoice.version_id,"input.invoice.version_id")] { source(id,owned,field)?; }
            revision(v.advance.revision,"input.advance.revision")?;
            revision(v.invoice.revision,"input.invoice.revision")?;
            // No cash account exists on AllocationInput: it consumes a genuinely paid source.
            // Canonical SQL owns supplier matching, periods, remaining amount and one-time claims.
        }
    }
    Ok(Validated(p))
}

pub fn validate_read(actor:&Actor,q:ReadQuery)->Result<ValidatedRead,Failure>{
    crate::business::services::authority::require_company_admin(actor,&q.company)?;
    if q.page==0 || q.page>100_000 || ![10,20,50,100].contains(&q.per_page){
        return Err(Failure::invalid("page","Pilih jumlah 10, 20, 50 atau 100 per halaman."))
    }
    text(&q.q,120,false,"q")?;
    match q.kind {
        ReadKind::PaidAdvances=>if q.supplier.is_none(){
            return Err(Failure::invalid("supplier_id","Pilih satu pemasok sebelum memilih sumber DP."))
        },
        ReadKind::Defaults=>if q.supplier.is_some()||!q.q.is_empty()||q.page!=1||q.per_page!=20{
            return Err(Failure::invalid("filter","Pengaturan memakai konteks perusahaan saat ini."))
        },
    }
    Ok(ValidatedRead(q))
}
