use crate::business::{
    models::{Actor,Failure,financial_document::DocumentAction,sales_returns::{Applied,Command,Preview,ReadKind,ReadQuery,ReadReply,Validated,ValidatedRead}},
    ports::sales_returns::SalesReturnsRepository,
    services::{financial_envelope,input::{Day,quantity,text,text_lines}},
};
use std::collections::BTreeSet;

pub struct SalesReturns<R>{repository:R}
impl<R:SalesReturnsRepository> SalesReturns<R>{
    pub fn new(repository:R)->Self{Self{repository}}
    pub async fn preview(&self,actor:&Actor,command:Command)->Result<Preview,Failure>{
        let checked=validate(actor,command,false)?;self.repository.preview(actor,&checked).await
    }
    pub async fn apply(&self,actor:&Actor,command:Command)->Result<Applied,Failure>{
        let checked=validate(actor,command,true)?;self.repository.apply(actor,&checked).await
    }
    pub async fn status(&self,actor:&Actor,command:Command)->Result<Applied,Failure>{
        let checked=validate(actor,command,true)?;self.repository.status(actor,&checked).await
    }
    pub async fn read(&self,actor:&Actor,query:ReadQuery)->Result<ReadReply,Failure>{
        let checked=validate_read(actor,query)?;self.repository.read(actor,&checked).await
    }
}
/// Boundary/authority only; SQL rechecks frozen source, current quota, fiscal
/// evidence, cutoff, physical dependency and every amount under canonical locks.
pub fn validate(actor:&Actor,command:Command,writing:bool)->Result<Validated,Failure>{
    financial_envelope::validate_document_identity(actor,&command.company_id,&command.request_id,
        &command.document_id,command.revision,command.action)?;
    let identities=[&command.request_id,&command.document_id,&command.source.document_id,&command.source.version_id];
    if identities.into_iter().collect::<BTreeSet<_>>().len()!=4{
        return Err(Failure::invalid("source","Identitas permintaan, retur dan sumber harus terpisah."));
    }
    if command.source.revision==0||command.source.revision>1_000_000{
        return Err(Failure::invalid("source.revision","Pilih versi Pengiriman yang sah."));
    }
    text_lines(&command.reason,1000,true,"reason")?;
    financial_envelope::validate_fingerprint(command.fingerprint.as_deref(),writing)?;
    Day::parse(&command.input.returned_on,"input.returned_on")?;
    if command.input.items.len()!=1{
        return Err(Failure::invalid("input.items","Satu retur memakai satu Pengiriman sumber."));
    }
    for item in &command.input.items{
        if quantity(&item.quantity,"input.items.quantity")?==0{
            return Err(Failure::invalid("input.items.quantity","Isi jumlah kembali yang lebih dari nol."));
        }
    }
    if let Some(evidence)=&command.input.fiscal_evidence{
        text(&evidence.reference,160,evidence.confirmed,"input.fiscal_evidence.reference")?;
        if evidence.confirmed||!evidence.document_on.is_empty(){
            Day::parse(&evidence.document_on,"input.fiscal_evidence.document_on")?;
        }
    }
    // Delete deliberately retains stored fields for native comparison. The
    // writer rejects edits to source/quantity/date; do not infer that here.
    Ok(Validated(command))
}
pub fn validate_read(actor:&Actor,q:ReadQuery)->Result<ValidatedRead,Failure>{
    crate::business::services::authority::require_company_admin(actor,&q.company)?;
    text(&q.q,160,false,"q")?;
    if q.page==0||q.page>100_000||![10,20,50,100].contains(&q.per_page){
        return Err(Failure::invalid("page","Pilih halaman dan jumlah 10, 20, 50 atau 100 yang sah."));
    }
    let requires_id=matches!(q.kind,ReadKind::Source|ReadKind::Document|ReadKind::History);
    if requires_id!=q.id.is_some(){return Err(Failure::invalid("id","Identitas tidak sesuai jenis pembacaan."));}
    if q.excluding_document.is_some()&&q.kind!=ReadKind::Source{
        return Err(Failure::invalid("excluding_document","Konteks koreksi hanya tersedia pada sumber yang dipilih."));
    }
    if q.selected.is_some()&&q.kind!=ReadKind::Choices{
        return Err(Failure::invalid("selected","Pilihan tersimpan hanya tersedia pada daftar pilihan."));
    }
    if q.status.is_some()&&q.kind!=ReadKind::Documents{
        return Err(Failure::invalid("status","Status hanya menyaring daftar retur."));
    }
    if !matches!(q.kind,ReadKind::Documents|ReadKind::Sources|ReadKind::Choices)&&!q.q.is_empty(){
        return Err(Failure::invalid("q","Pencarian tidak tersedia pada detail ini."));
    }
    Ok(ValidatedRead(q))
}

#[cfg(test)]
mod tests{
    use super::*;
    use crate::business::models::{Id,sales_returns::{Input,Item,SourceKind,SourceRef}};
    fn id(n:u8)->Id{Id::parse(&format!("00000000-0000-4000-8000-{n:012x}"),"id").unwrap()}
    fn actor()->Actor{Actor{id:id(1),company:id(2),company_admin:true}}
    fn command()->Command{Command{company_id:id(2),request_id:id(3),document_id:id(4),revision:0,action:DocumentAction::Create,
      source:SourceRef{kind:SourceKind::UnbilledDelivery,document_id:id(5),version_id:id(6),revision:1},reason:"Barang kembali".into(),fingerprint:None,
      input:Input{returned_on:"2026-12-10".into(),items:vec![Item{source_id:id(7),quantity:"4".into(),destination_warehouse_id:id(8)}],fiscal_evidence:None}}}
    #[test]fn manual_company_authority_is_required_before_validation(){
        let mut a=actor();a.company_admin=false;assert_eq!(validate(&a,command(),false).unwrap_err().code,"forbidden");
        a.company_admin=true;a.company=id(9);assert_eq!(validate(&a,command(),false).unwrap_err().code,"forbidden");
    }
    #[test]fn canonical_event_is_not_fabricated_but_source_ids_cannot_collide(){
        assert!(validate(&actor(),command(),false).is_ok());
        let mut c=command();c.request_id=c.source.document_id.clone();assert_eq!(validate(&actor(),c,false).unwrap_err().field,"source");
    }
    #[test]fn explicit_snapshot_and_original_revision_are_required_for_writing(){
        assert_eq!(validate(&actor(),command(),true).unwrap_err().field,"fingerprint");
        let mut c=command();c.fingerprint=Some("a".repeat(64));assert!(validate(&actor(),c.clone(),true).is_ok());
        c.action=DocumentAction::Update;assert_eq!(validate(&actor(),c.clone(),true).unwrap_err().field,"revision");
        c.revision=1;assert!(validate(&actor(),c,true).is_ok());
    }
    #[test]fn one_positive_source_line_and_no_implicit_zero_return(){
        for quantity in ["0","0.000000","1.0000001"]{
            let mut c=command();c.input.items[0].quantity=quantity.into();assert!(validate(&actor(),c,false).is_err());
        }
        let mut c=command();c.input.items.push(c.input.items[0].clone());assert_eq!(validate(&actor(),c,false).unwrap_err().field,"input.items");
    }
    #[test]fn delete_still_carries_stored_fields_for_the_canonical_comparison(){
        let mut c=command();c.action=DocumentAction::Delete;c.revision=3;c.fingerprint=Some("a".repeat(64));
        assert!(validate(&actor(),c,true).is_ok());
    }
    #[test]fn preview_does_not_assume_fiscal_confirmation_or_new_rate(){
        let mut c=command();c.reason="Barang kembali\nPemeriksaan penerima".into();assert!(validate(&actor(),c.clone(),false).is_ok());
        c.input.fiscal_evidence=Some(crate::business::models::sales_returns::FiscalEvidence{reference:String::new(),document_on:String::new(),confirmed:true});
        assert_eq!(validate(&actor(),c,false).unwrap_err().field,"input.fiscal_evidence.reference");
    }
}
