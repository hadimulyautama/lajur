//! Pure boundary validation. No client cost, capacity or unit ratio is trusted.
use crate::business::{models::{Actor,Failure,Id,advances::Outcome,purchasing::{Action,Applied},lot_conversion::*},
    ports::lot_conversion::LotConversionRepository,
    services::{financial_envelope::{self,Identity},input::{quantity,minor,text,Day}}};
use std::collections::BTreeSet;
pub const MAX_AMOUNT_MINOR:u64=100_000_000_000_000;
pub const MAX_ROWS:usize=20;
pub const MAX_LOT_ALLOCATIONS:usize=100;
pub struct LotConversion<R>{repository:R}
impl<R:LotConversionRepository> LotConversion<R>{
    pub fn new(repository:R)->Self{Self{repository}}
    pub async fn preview(&self,actor:&Actor,p:Command,today:Day)->Result<Preview,Failure>{let p=validate(actor,p,today,false)?;self.repository.preview(actor,&p).await}
    pub async fn apply(&self,actor:&Actor,p:Command,today:Day)->Result<Applied,Failure>{let p=validate(actor,p,today,true)?;self.repository.apply(actor,&p).await}
    pub async fn cancel(&self,actor:&Actor,p:Command,today:Day)->Result<Outcome,Failure>{let p=validate(actor,p,today,true)?;self.repository.cancel(actor,&p).await}
    pub async fn availability(&self,actor:&Actor,q:AvailabilityQuery,today:Day)->Result<AvailabilityReply,Failure>{let q=validate_availability(actor,q,today)?;self.repository.availability(actor,&q).await}
    pub async fn read(&self,actor:&Actor,q:ReadQuery)->Result<ReadReply,Failure>{let q=validate_read(actor,q)?;self.repository.read(actor,&q).await}
}
fn amount(raw:&str,field:&str)->Result<u64,Failure>{let n=minor(raw,field)?;if n>MAX_AMOUNT_MINOR{return Err(Failure::invalid(field,"Nilai melampaui batas jurnal."))}Ok(n)}
fn source(id:&Id,p:&Command,field:&str)->Result<(),Failure>{if [&p.company_id,&p.request_id,&p.event_id,&p.document_id].contains(&id){return Err(Failure::invalid(field,"Identitas sumber tidak boleh memakai identitas permintaan atau dokumen."))}Ok(())}
pub fn validate(actor:&Actor,p:Command,today:Day,writing:bool)->Result<Validated,Failure>{
    financial_envelope::validate_identity(actor,Identity{company:&p.company_id,request:&p.request_id,event:&p.event_id,document:&p.document_id,revision:p.revision,action:p.action,reason:&p.reason})?;
    if [&p.request_id,&p.event_id,&p.document_id].contains(&&p.company_id){return Err(Failure::invalid("company_id","Identitas perusahaan dan transaksi harus berbeda."))}
    financial_envelope::validate_fingerprint(p.fingerprint.as_deref(),writing)?;
    if p.action==Action::Delete {if p.input.is_some(){return Err(Failure::invalid("input","Hapus menggunakan dokumen dan tanggal yang tersimpan."))}return Ok(Validated(p))}
    let v=p.input.as_ref().ok_or_else(||Failure::invalid("input","Lengkapi isian konversi."))?;
    source(&v.warehouse_id,&p,"input.warehouse_id")?;source(&v.manufactured_product_id,&p,"input.manufactured_product_id")?;
    if Day::parse(&v.date,"input.date")?>today{return Err(Failure::invalid("input.date","Tanggal tidak boleh di masa depan."))}
    if v.formula_revision==0||v.formula_revision>1_000_000{return Err(Failure::invalid("input.formula_revision","Pilih versi formula yang sah."))}
    text(&v.reference,240,false,"input.reference")?;text(&v.output.unit,80,true,"input.output.unit")?;
    if quantity(&v.output.quantity,"input.output.quantity")?==0{return Err(Failure::invalid("input.output.quantity","Hasil utama harus positif."))}
    if v.materials.is_empty()||v.materials.len()>MAX_ROWS{return Err(Failure::invalid("input.materials","Isi satu sampai 20 baris bahan."))}
    let mut allocation_count=0;let mut has_positive_material=false;
    for (i,m) in v.materials.iter().enumerate(){
        let f=format!("input.materials.{i}");source(&m.product_id,&p,&format!("{f}.product_id"))?;text(&m.unit,80,true,&format!("{f}.unit"))?;
        let q=quantity(&m.quantity,&format!("{f}.quantity"))?;
        has_positive_material|=q>0;
        if (q==0)!=m.lots.is_empty(){return Err(Failure::invalid(format!("{f}.lots"),"Bahan positif membutuhkan lot; bahan nol tidak boleh memakai lot."))}
        allocation_count+=m.lots.len();if allocation_count>MAX_LOT_ALLOCATIONS{return Err(Failure::invalid("input.materials","Maksimal 100 alokasi lot."))}
        let mut seen=BTreeSet::new();
        for (j,l) in m.lots.iter().enumerate(){let f=format!("{f}.lots.{j}");source(&l.lot_id,&p,&format!("{f}.lot_id"))?;
            if !seen.insert(&l.lot_id)||l.revision==0||l.revision>1_000_000{return Err(Failure::invalid(format!("{f}.lot_id"),"Lot dalam satu baris harus unik dan memakai revisi yang sah."))}
            if quantity(&l.quantity_base,&format!("{f}.quantity_base"))?==0{return Err(Failure::invalid(format!("{f}.quantity_base"),"Alokasi lot harus positif."))}
        }
    }
    if !has_positive_material{return Err(Failure::invalid("input.materials","Konversi memerlukan setidaknya satu bahan positif."))}
    if v.process_costs.len()>MAX_ROWS||v.byproducts.len()>MAX_ROWS{return Err(Failure::invalid("input","Maksimal 20 baris biaya dan 20 hasil samping."))}
    let mut process_total=0u64;
    for (i,c) in v.process_costs.iter().enumerate(){text(&c.account,240,true,&format!("input.process_costs.{i}.account"))?;
        process_total=process_total.checked_add(amount(&c.amount_minor,&format!("input.process_costs.{i}.amount_minor"))?).filter(|n|*n<=MAX_AMOUNT_MINOR).ok_or_else(||Failure::invalid("input.process_costs","Total biaya melampaui batas jurnal."))?;
    }
    text(&v.book_allocation_basis,480,!v.byproducts.is_empty(),"input.book_allocation_basis")?;
    let mut outputs=BTreeSet::from([&v.manufactured_product_id]);
    let mut side_ids=BTreeSet::new();let mut zero_side_ids=BTreeSet::new();let mut side_total=0u64;
    for (i,b) in v.byproducts.iter().enumerate(){let f=format!("input.byproducts.{i}");source(&b.product_id,&p,&format!("{f}.product_id"))?;
        if !outputs.insert(&b.product_id){return Err(Failure::invalid(format!("{f}.product_id"),"SKU hasil utama dan samping harus berbeda."))}
        text(&b.unit,80,true,&format!("{f}.unit"))?;let q=quantity(&b.quantity,&format!("{f}.quantity"))?;
        let n=amount(&b.book_value_minor,&format!("{f}.book_value_minor"))?;
        if q==0&&n!=0{return Err(Failure::invalid(format!("{f}.book_value_minor"),"Hasil nol harus bernilai nol."))}
        side_total=side_total.checked_add(n).filter(|n|*n<=MAX_AMOUNT_MINOR).ok_or_else(||Failure::invalid("input.byproducts","Total nilai hasil samping melampaui batas jurnal."))?;
        side_ids.insert(&b.product_id);if q==0{zero_side_ids.insert(&b.product_id);}
    }
    if let Some(a)=&v.operational_allocation{
        text(&a.basis,480,true,"input.operational_allocation.basis")?;
        if a.side_values.len()!=side_ids.len(){return Err(Failure::invalid("input.operational_allocation.side_values","Alokasi harus memuat setiap hasil samping tepat sekali."))}
        let mut seen=BTreeSet::new();let mut sum=0u64;
        for (i,s) in a.side_values.iter().enumerate(){let f=format!("input.operational_allocation.side_values.{i}");
            if !side_ids.contains(&s.product_id)||!seen.insert(&s.product_id){return Err(Failure::invalid(format!("{f}.product_id"),"Pilih setiap hasil samping tepat sekali."))}
            let n=amount(&s.amount_minor,&format!("{f}.amount_minor"))?;
            if zero_side_ids.contains(&s.product_id)&&n!=0{return Err(Failure::invalid(format!("{f}.amount_minor"),"Hasil nol harus bernilai nol."))}
            sum=sum.checked_add(n).filter(|n|*n<=MAX_AMOUNT_MINOR).ok_or_else(||Failure::invalid("input.operational_allocation.side_values","Total alokasi melampaui batas."))?;
        }
        // Comparison with known operational lot costs occurs only under repository locks.
    }
    Ok(Validated(p))
}
pub fn validate_read(actor:&Actor,q:ReadQuery)->Result<ValidatedRead,Failure>{
    crate::business::services::authority::require_company_admin(actor, &q.company)?;
    if q.page==0||q.page>100_000||![10,20,50,100].contains(&q.per_page){return Err(Failure::invalid("page","Pilih jumlah 10, 20, 50 atau 100 per halaman."))}
    text(&q.q,120,false,"q")?;
    let single=matches!(q.kind,ReadKind::Formula|ReadKind::Detail|ReadKind::Request);
    if q.kind!=ReadKind::Lots&&(single||q.kind==ReadKind::History)!=q.id.is_some(){return Err(Failure::invalid("id","Identitas tidak sesuai operasi baca."))}
    if q.document_revision.is_some()!=(q.kind==ReadKind::Lots&&q.id.is_some())||q.document_revision.is_some_and(|r|r==0||r>1_000_000){return Err(Failure::invalid("document_revision","Pilih revisi dokumen aktif untuk lot koreksi."))}
    if single&&(q.page!=1||q.per_page!=20){return Err(Failure::invalid("page","Detail tunggal tidak menerima halaman tambahan."))}
    if (single||q.kind==ReadKind::History)&&!q.q.is_empty(){return Err(Failure::invalid("q","Pencarian tidak tersedia pada operasi ini."))}
    if q.kind==ReadKind::Lots&&(q.warehouse_id.is_none()||q.product_id.is_none()){return Err(Failure::invalid("product_id","Pilih gudang dan SKU sebelum memilih lot."))}
    if q.warehouse_id.is_some()&&!matches!(q.kind,ReadKind::Lots|ReadKind::Documents){return Err(Failure::invalid("warehouse_id","Filter gudang tidak tersedia."))}
    if q.product_id.is_some()&&!matches!(q.kind,ReadKind::Lots|ReadKind::Documents){return Err(Failure::invalid("product_id","Filter SKU tidak tersedia."))}
    Ok(ValidatedRead(q))
}

#[cfg(test)]
mod tests {
    use super::*;
    fn id(n:u32)->Id {Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"),"id").unwrap()}
    fn actor()->Actor {Actor{id:id(1),company:id(2),company_admin:true}}
    fn day()->Day {Day::parse("2026-12-10","today").unwrap()}
    fn command()->Command {Command {company_id:id(2),request_id:id(3),event_id:id(4),document_id:id(5),revision:0,action:Action::Create,reason:String::new(),fingerprint:None,input:Some(Input {
        warehouse_id:id(10),date:"2026-12-10".into(),manufactured_product_id:id(11),formula_revision:1,reference:"QA lot gabah A/B".into(),output:Output{quantity:"6700".into(),unit:"kg".into()},
        materials:vec![Material{product_id:id(12),unit:"kg".into(),quantity:"10000".into(),lots:vec![LotAllocation{lot_id:id(20),revision:1,quantity_base:"6000".into()},LotAllocation{lot_id:id(21),revision:2,quantity_base:"4000".into()}]}],
        process_costs:vec![ProcessCost{account:"5100".into(),amount_minor:"5000000".into()}],byproducts:vec![],book_allocation_basis:String::new(),operational_allocation:None
    })}}
    fn input(p:&mut Command)->&mut Input {p.input.as_mut().unwrap()}
    #[test]
    fn mixture_preserves_raw_rows_and_allocation_order_before_aggregation(){
        let mut p=command();let second=input(&mut p).materials[0].clone();input(&mut p).materials.push(second);
        let out=validate(&actor(),p,day(),false).unwrap();let rows=&out.command().input.as_ref().unwrap().materials;
        assert_eq!(rows.len(),2);assert_eq!(rows[0].product_id,rows[1].product_id);assert_eq!(rows[0].lots[0].lot_id,id(20));assert_eq!(rows[0].lots[1].lot_id,id(21));
        // Per-row unit ratios and aggregate source capacity remain server checks.
    }
    #[test]
    fn duplicate_lot_in_one_row_is_rejected_but_same_lot_across_rows_is_not(){
        let mut p=command();input(&mut p).materials[0].lots[1].lot_id=id(20);
        assert_eq!(validate(&actor(),p,day(),false).unwrap_err().field,"input.materials.0.lots.1.lot_id");
        let mut p=command();let m=input(&mut p).materials[0].clone();input(&mut p).materials.push(m);
        assert!(validate(&actor(),p,day(),false).is_ok());
    }
    #[test]
    fn optional_zero_material_has_no_lot_event_but_cannot_hide_allocations(){
        let mut p=command();let mut zero=input(&mut p).materials[0].clone();zero.quantity="0".into();zero.lots.clear();input(&mut p).materials.push(zero);
        assert!(validate(&actor(),p.clone(),day(),false).is_ok());
        input(&mut p).materials[1].lots.push(LotAllocation{lot_id:id(30),revision:1,quantity_base:"0.000001".into()});
        assert!(validate(&actor(),p,day(),false).is_err());
        let mut p=command();input(&mut p).materials[0].quantity="0".into();input(&mut p).materials[0].lots.clear();assert!(validate(&actor(),p,day(),false).is_err());
    }
    #[test]
    fn positive_material_needs_positive_exact_lots_and_bound_revisions(){
        for value in ["0","-1","1e3","1.0000001","1000000000.000001"] {let mut p=command();input(&mut p).materials[0].lots[0].quantity_base=value.into();assert!(validate(&actor(),p,day(),false).is_err(),"{value}");}
        for revision in [0,1_000_001]{let mut p=command();input(&mut p).materials[0].lots[0].revision=revision;assert!(validate(&actor(),p,day(),false).is_err());}
        let mut p=command();input(&mut p).materials[0].lots.clear();assert!(validate(&actor(),p,day(),false).is_err());
        let mut p=command();input(&mut p).materials[0].lots[0].quantity_base="0.000001".into();assert!(validate(&actor(),p,day(),false).is_ok());
    }
    #[test]
    fn count_cap_is_global_not_100_lots_per_material(){
        let mut p=command();input(&mut p).materials[0].lots=(0..100).map(|n|LotAllocation{lot_id:id(100+n),revision:1,quantity_base:"1".into()}).collect();
        assert!(validate(&actor(),p.clone(),day(),false).is_ok());
        let mut extra=input(&mut p).materials[0].clone();extra.lots=vec![LotAllocation{lot_id:id(300),revision:1,quantity_base:"1".into()}];input(&mut p).materials.push(extra);assert!(validate(&actor(),p,day(),false).is_err());
    }
    #[test]
    fn output_identity_zero_side_and_explicit_book_basis_are_guarded(){
        let mut p=command();input(&mut p).byproducts.push(Byproduct{product_id:id(30),unit:"kg".into(),quantity:"0".into(),book_value_minor:"0".into()});
        assert!(validate(&actor(),p.clone(),day(),false).is_err());input(&mut p).book_allocation_basis="Nilai samping tetap, sisa hasil utama".into();assert!(validate(&actor(),p.clone(),day(),false).is_ok());
        input(&mut p).byproducts[0].book_value_minor="1".into();assert!(validate(&actor(),p.clone(),day(),false).is_err());
        input(&mut p).byproducts[0].book_value_minor="0".into();input(&mut p).byproducts[0].product_id=id(11);assert!(validate(&actor(),p,day(),false).is_err());
    }
    #[test]
    fn optional_operational_side_allocation_is_independent_of_book_side_value(){
        let mut p=command();input(&mut p).byproducts.push(Byproduct{product_id:id(30),unit:"kg".into(),quantity:"100".into(),book_value_minor:"500".into()});input(&mut p).book_allocation_basis="Dasar buku".into();
        assert!(validate(&actor(),p.clone(),day(),false).is_ok());assert!(input(&mut p).operational_allocation.is_none());
        input(&mut p).operational_allocation=Some(OperationalAllocation{basis:"Dasar batch operasional".into(),side_values:vec![SideValue{product_id:id(30),amount_minor:"300".into()}]});
        assert!(validate(&actor(),p.clone(),day(),false).is_ok());
        input(&mut p).operational_allocation.as_mut().unwrap().side_values[0].product_id=id(31);assert!(validate(&actor(),p,day(),false).is_err());
    }
    #[test]
    fn operational_allocation_cannot_omit_repeat_or_value_a_zero_output(){
        let mut p=command();input(&mut p).byproducts=vec![Byproduct{product_id:id(30),unit:"kg".into(),quantity:"0".into(),book_value_minor:"0".into()}];input(&mut p).book_allocation_basis="Dasar buku".into();
        input(&mut p).operational_allocation=Some(OperationalAllocation{basis:"Dasar batch".into(),side_values:vec![]});assert!(validate(&actor(),p.clone(),day(),false).is_err());
        input(&mut p).operational_allocation.as_mut().unwrap().side_values=vec![SideValue{product_id:id(30),amount_minor:"1".into()}];assert!(validate(&actor(),p.clone(),day(),false).is_err());
        input(&mut p).operational_allocation.as_mut().unwrap().side_values[0].amount_minor="0".into();assert!(validate(&actor(),p.clone(),day(),false).is_ok());
        input(&mut p).byproducts.push(Byproduct{product_id:id(31),unit:"kg".into(),quantity:"1".into(),book_value_minor:"0".into()});let a=input(&mut p).operational_allocation.as_mut().unwrap();a.side_values.push(a.side_values[0].clone());assert!(validate(&actor(),p,day(),false).is_err());
    }
    #[test]
    fn totals_and_rows_cannot_exceed_canonical_writer_limits(){
        let mut p=command();input(&mut p).process_costs=vec![ProcessCost{account:"5100".into(),amount_minor:MAX_AMOUNT_MINOR.to_string()},ProcessCost{account:"5100".into(),amount_minor:"1".into()}];assert!(validate(&actor(),p,day(),false).is_err());
        let mut p=command();let m=input(&mut p).materials[0].clone();input(&mut p).materials=vec![m;21];assert!(validate(&actor(),p,day(),false).is_err());
    }
    #[test]
    fn tenant_manual_role_identity_and_source_ids_are_distinct(){
        let mut a=actor();a.company=id(99);assert_eq!(validate(&a,command(),day(),false).unwrap_err().code,"forbidden");a=actor();a.company_admin=false;assert_eq!(validate(&a,command(),day(),false).unwrap_err().code,"forbidden");
        let mut p=command();p.request_id=p.company_id.clone();assert!(validate(&actor(),p,day(),false).is_err());
        let mut p=command();input(&mut p).materials[0].lots[0].lot_id=id(4);assert!(validate(&actor(),p,day(),false).is_err());
    }
    #[test]
    fn delete_and_correction_envelope_preserve_canonical_source_contract(){
        let mut p=command();p.action=Action::Delete;p.revision=1;p.reason="Salah lot".into();p.fingerprint=Some("a".repeat(64));assert!(validate(&actor(),p.clone(),day(),true).is_err());p.input=None;assert!(validate(&actor(),p,day(),true).is_ok());
        assert!(validate(&actor(),command(),day(),true).is_err());let mut p=command();p.fingerprint=Some("a".repeat(64));assert!(validate(&actor(),p.clone(),day(),true).is_ok());p.action=Action::Update;p.revision=1;assert!(validate(&actor(),p.clone(),day(),true).is_err());p.reason="Koreksi lot".into();assert!(validate(&actor(),p,day(),true).is_ok());
        // Immutable update date and source revision must be rechecked under lock.
    }
    #[test]
    fn calendar_and_future_dates_fail_before_persistence(){for date in ["2026-02-29","2026-12-11"]{let mut p=command();input(&mut p).date=date.into();assert!(validate(&actor(),p,day(),false).is_err());}}
    #[test]
    fn empty_reference_is_accepted_without_requiring_extra_operator_work(){let mut p=command();input(&mut p).reference.clear();assert!(validate(&actor(),p,day(),false).is_ok());}
    #[cfg(feature="channel")]
    #[test]
    fn omitted_optional_wire_fields_equal_none_without_rewriting_the_command(){
        let mut raw=serde_json::to_value(command()).unwrap();raw.as_object_mut().unwrap().remove("fingerprint");raw["input"].as_object_mut().unwrap().remove("operational_allocation");raw["input"]["reference"]=serde_json::json!("");
        let p:Command=serde_json::from_value(raw).unwrap();assert!(p.fingerprint.is_none());assert!(p.input.as_ref().unwrap().operational_allocation.is_none());assert!(validate(&actor(),p.clone(),day(),false).is_ok());assert!(validate(&actor(),p,day(),true).is_err());
        let mut raw=serde_json::to_value(command()).unwrap();raw["action"]=serde_json::json!("delete");raw["revision"]=serde_json::json!(1);raw["reason"]=serde_json::json!("Salah catat");raw.as_object_mut().unwrap().remove("input");raw.as_object_mut().unwrap().remove("fingerprint");assert!(validate(&actor(),serde_json::from_value(raw).unwrap(),day(),false).is_ok());
    }
    #[test]
    fn lot_reads_need_both_company_scoped_sku_and_warehouse_and_bounded_pages(){
        let q=ReadQuery{company:id(2),kind:ReadKind::Lots,id:None,document_revision:None,warehouse_id:Some(id(10)),product_id:Some(id(12)),q:String::new(),page:1,per_page:20};
        assert!(validate_read(&actor(),q.clone()).is_ok());let mut v=q.clone();v.product_id=None;assert!(validate_read(&actor(),v).is_err());let mut v=q.clone();v.per_page=21;assert!(validate_read(&actor(),v).is_err());let mut v=q.clone();v.company=id(99);assert_eq!(validate_read(&actor(),v).unwrap_err().code,"forbidden");let mut v=q;v.kind=ReadKind::Warehouses;assert!(validate_read(&actor(),v).is_err());
    }
    #[test]
    fn correction_lot_picker_requires_exact_document_revision_and_cannot_leak_to_other_reads(){
        let q=ReadQuery{company:id(2),kind:ReadKind::Lots,id:Some(id(9)),document_revision:Some(2),warehouse_id:Some(id(10)),product_id:Some(id(12)),q:String::new(),page:2,per_page:10};assert!(validate_read(&actor(),q.clone()).is_ok());
        for revision in [None,Some(0),Some(1_000_001)]{let mut v=q.clone();v.document_revision=revision;assert!(validate_read(&actor(),v).is_err());}
        let mut v=q.clone();v.id=None;assert!(validate_read(&actor(),v).is_err());let mut v=q;v.kind=ReadKind::Detail;v.warehouse_id=None;v.product_id=None;assert!(validate_read(&actor(),v).is_err());
    }
    #[cfg(feature="channel")]
    #[test]
    fn wire_cannot_supply_financial_policy_cost_actor_or_source_snapshot(){
        for field in ["actor_id","book_method","operational_cost_minor","book_value_minor"]{let mut raw=serde_json::to_value(command()).unwrap();raw["input"][field]=serde_json::json!("injected");assert!(serde_json::from_value::<Command>(raw).is_err(),"{field}");}
        let mut raw=serde_json::to_value(command()).unwrap();raw["input"]["materials"][0]["lots"][0]["price_minor"]=serde_json::json!("1");assert!(serde_json::from_value::<Command>(raw).is_err());
        let mut raw=serde_json::to_value(command()).unwrap();raw["actor_id"]=serde_json::json!(id(99));assert!(serde_json::from_value::<Command>(raw).is_err());
        let wire=serde_json::to_string(&command()).unwrap();let duplicated=wire.replace("\"quantity_base\":\"6000\"","\"quantity_base\":\"6000\",\"quantity_base\":\"1\"");assert_ne!(wire,duplicated);assert!(serde_json::from_str::<Command>(&duplicated).is_err());
    }
    #[cfg(feature="channel")]
    #[test]
    fn unknown_operational_cost_is_not_zero_and_roundtrip_keeps_raw_rows(){
        let mut p=command();let second=input(&mut p).materials[0].clone();input(&mut p).materials.push(second);let wire=serde_json::to_value(&p).unwrap();let back:Command=serde_json::from_value(wire.clone()).unwrap();assert_eq!(serde_json::to_value(back).unwrap(),wire);
        assert_eq!(serde_json::to_value(BookMethod::Fifo).unwrap(),"FIFO");assert!(serde_json::from_str::<BookMethod>("\"SELECTED_LOT\"").is_err());
        let lot=Lot{lot_id:id(20),revision:1,product:crate::business::models::reads::Choice{value:id(12).to_string(),label:"Gabah".into()},warehouse:crate::business::models::reads::Choice{value:id(10).to_string(),label:"Gudang".into()},label:"Lot belum teridentifikasi".into(),base_unit:"kg".into(),available_quantity_base:"10000".into(),operational_cost_minor:None,origin:LotOrigin{kind:OriginKind::Unidentified,document_id:None,number:None,document_date:None,stock_recognized_on:None,detail_path:None,supplier_batch:None},origin_quantity_base:"10000".into(),origin_operational_cost_minor:None};
        let wire=serde_json::to_value(&lot).unwrap();assert!(wire["operational_cost_minor"].is_null());assert!(wire["origin"]["document_id"].is_null());let mut zero=lot;zero.operational_cost_minor=Some("0".into());assert_eq!(serde_json::to_value(zero).unwrap()["operational_cost_minor"],"0");
    }
}

/// One closed date/formula/warehouse context. SQL resolves all material ratios.
pub fn validate_availability(actor:&Actor,q:AvailabilityQuery,today:Day)->Result<ValidatedAvailability,Failure>{
    crate::business::services::authority::require_company_admin(actor,&q.company)?;
    if Day::parse(&q.date,"date")?>today{return Err(Failure::invalid("date","Tanggal tidak boleh di masa depan."))}
    if q.formula_revision==0||q.formula_revision>1_000_000{return Err(Failure::invalid("formula_revision","Versi formula tidak sah."))}
    if q.page==0||q.page>100_000||![10,20,50,100].contains(&q.per_page){return Err(Failure::invalid("page","Halaman tidak sah."))}
    text(&q.q,120,false,"q")?;
    if q.product.is_none()&&(!q.q.is_empty()||q.page!=1||q.per_page!=20){return Err(Failure::invalid("filter","Ringkasan tidak dipaginasi."))}
    Ok(ValidatedAvailability(q))
}

#[cfg(test)]mod availability_tests {
    use super::*;
    fn id(n:u32)->Id{Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"),"id").unwrap()}
    fn actor()->Actor{Actor{id:id(1),company:id(2),company_admin:true}}
    fn query()->AvailabilityQuery{AvailabilityQuery{company:id(2),warehouse:id(3),date:"2026-12-10".into(),formula:id(4),formula_revision:1,product:None,q:String::new(),page:1,per_page:20}}
    fn today()->Day{Day::parse("2026-12-11","today").unwrap()}
    #[test]fn date_is_real_not_future_and_never_replaced_by_today(){
        let p=validate_availability(&actor(),query(),today()).unwrap();assert_eq!(p.query().date,"2026-12-10");
        for raw in ["2026-02-29","2026-12-12","today",""]{let mut q=query();q.date=raw.into();assert!(validate_availability(&actor(),q,today()).is_err())}
    }
    #[test]fn authority_remains_current_actor_and_company(){
        let mut a=actor();a.company_admin=false;assert_eq!(validate_availability(&a,query(),today()).unwrap_err().code,"forbidden");
        let mut q=query();q.company=id(99);assert_eq!(validate_availability(&actor(),q,today()).unwrap_err().code,"forbidden");
    }
    #[test]fn summary_has_no_pagination_and_lot_read_is_bounded(){
        let mut q=query();q.page=2;assert!(validate_availability(&actor(),q.clone(),today()).is_err());
        q.product=Some(id(5));assert!(validate_availability(&actor(),q.clone(),today()).is_ok());
        for size in [0,15,200]{q.per_page=size;assert!(validate_availability(&actor(),q.clone(),today()).is_err())}
        q.per_page=20;q.formula_revision=0;assert!(validate_availability(&actor(),q,today()).is_err());
    }
}
