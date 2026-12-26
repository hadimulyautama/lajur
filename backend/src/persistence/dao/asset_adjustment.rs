//! Existing public62 only. No private RPC grant, raw SELECT or second writer.
//! The compiled candidate seal still requires live metadata verification and final combined QA.
use crate::business::models::Failure;
pub use super::combined76::{REGISTRY_SHA,PRESENT_SQL,REGISTRY_SQL};
/// Marks a refusal whose cause is not known; never an eligibility or version claim.
pub const UNVERIFIED:&str="read.unverified";
pub const HISTORY:&str="riwayat_penyesuaian";
/// Why an action cannot be reviewed or saved. Only a changed version is a version conflict.
fn action_refusal(message:&str)->Option<Failure>{
 let(code,field,text)=match message{
  "Versi aset berubah; tinjau ulang"=>("conflict","input.versi","Aset sudah disesuaikan sejak halaman ini dibuka. Muat ulang rincian, lalu tinjau kembali."),
  "Komponen sudah dipisah atau dihentikan"=>("conflict","input.jenis","Aset ini sudah dipisah menjadi komponen atau pernah dihentikan. Pemisahan hanya tersedia satu kali."),
  "Pisahkan alokasi komponen dahulu"=>("conflict","input.jenis","Pisahkan aset menjadi komponen lebih dahulu, lalu ganti salah satunya."),
  "Komponen sudah mulai, dihentikan, atau tidak dapat diaktifkan"=>("conflict","input.komponen","Penyusutan komponen ini tidak dapat dimulai: sudah berjalan, sudah dihentikan, atau asetnya Tanpa Penyusutan."),
  "Komponen belum mulai atau sudah dihentikan permanen"=>("conflict","input.komponen","Komponen ini tidak dapat dihentikan: penyusutannya belum dimulai atau sudah dihentikan permanen."),
  "Penghentian permanen tidak diaktifkan ulang melalui renovasi"=>("conflict","input.komponen","Komponen ini sudah dihentikan permanen dan tidak dapat direnovasi."),
  "Gunakan halaman Penyusutan Buku untuk jadwal asal; komponen revisi belum ada"=>("conflict","input.jenis","Aset belum memiliki komponen. Gunakan halaman Penyusutan dan otomasi."),
  "Jadwal lama aktif; isi tanggal penerus eksplisit"|"Pilih tanggal penerus eksplisit untuk setiap komponen"=>("validation","input.mulai","Penyusutan sedang berjalan. Isi tanggal mulai penyusutan berikutnya."),
  "Akun rugi pelepasan tidak sah"=>("validation","input.akun_rugi","Pilih akun beban aktif untuk kerugian pelepasan, berbeda dari akun aset dan penyusutan."),
  "Hasil pelepasan tidak nihil; kontrak penerimaan dan laba/rugi belum dipetakan"=>("validation","input.hasil_pelepasan","Hasil pelepasan harus 0. Penerimaan dari pelepasan belum didukung."),
  "Identitas atau nama komponen baru tidak sah"=>("validation","input.nama","Isi nama komponen baru."),
  "Sumber sudah digunakan atau tidak mencukupi"=>("insufficient_source","input.jumlah","Sisa sumber biaya tidak mencukupi atau sudah habis dipakai."),
  "Sumber alokasi Pembelian tidak ada, ambigu, berubah atau sudah dibalik"|"Klaim sumber dan nilai kanonis tidak cocok"|"Sumber, biaya atau pajaknya belum terverifikasi"|"Jurnal kapitalisasi sumber tidak cocok"=>("conflict","input.sumber","Sumber biaya tidak dapat dipakai karena Pembeliannya belum cocok. Periksa dokumen Pembelian."),
  "Pilih sumber biaya"=>("validation","input.sumber","Pilih sumber biaya Pembelian."),
  "Periode tanggal efektif tertutup atau tidak tersedia"|"Periode posting tertutup; tanggal asli tidak digeser"=>("period_closed","input.efektif","Tanggal efektif berada di periode yang tertutup atau belum tersedia. Pilih tanggal dalam periode terbuka."),
  "Periksa status, jurnal aktual dan periode lama yang tertunda; tanggal tidak digeser"|"Pemisahan tidak boleh melewati periode jadwal aktif"|"Revisi tidak boleh melewati periode jadwal aktif"=>("conflict","input.efektif","Tanggal efektif belum dapat dipakai: di masa depan, mendahului pembukuan terakhir, atau masih ada penyusutan yang belum dibukukan."),
  "Tanggal adopsi tidak boleh mendahului sumber dan kesiapan pekerjaan"=>("validation","input.efektif","Tanggal efektif tidak boleh lebih awal dari tanggal sumber biaya dan kesiapannya."),
  "Tanpa Penyusutan tidak menerima umur, residu atau jadwal"|"Tanpa Penyusutan tidak menerima jadwal komponen"=>("validation","input.umur","Aset Tanpa Penyusutan tidak menerima umur, residu, atau tanggal mulai."),
  "Rencana baru harus prospektif tanpa tanggal atau histori otomatis"=>("validation","input.mulai","Tanggal mulai tidak boleh sebelum tanggal efektif, dan tanggal pembukuan pertamanya tidak boleh sudah lewat."),
  "Kesiapan jadwal baru belum terverifikasi"|"Kesiapan hasil pekerjaan belum mendukung mulai"=>("validation","input.mulai","Tanggal mulai tidak boleh sebelum aset atau hasil pekerjaannya siap digunakan."),
  "Total alokasi dan buku induk tidak cocok"=>("validation","input.jumlah_komponen","Jumlah nilai perolehan dan akumulasi semua komponen harus sama dengan nilai aset."),
  _=>return None};
 Some(Failure{code,field:field.into(),message:text})
}
/// The writer repeats the preview checks; its own rollback makes these safe to name.
pub fn apply_refusal(state:&str,message:&str)->Option<Failure>{if matches!(state,"P0003"|"22023"){action_refusal(message)}else{None}}
/// One server-log line for tracing. The database text goes here and nowhere else.
pub fn diagnostic(trace:&str,kind:Option<&str>,state:&str,message:&str)->String{
 let text=message.chars().take(300).map(|c|if c.is_control(){' '}else{c}).collect::<String>();
 serde_json::json!({"event":"asset_adjustment_read_unverified","request_id":trace,"kind":kind,"sqlstate":state,"message":text}).to_string()
}
/// Reads only. The guard text stays private; each known refusal becomes one stable
/// `eligibility.*` field so a page never presents it as a version conflict.
pub fn read_refusal(kind:Option<&str>,state:&str,message:&str)->Option<Failure>{
 if !matches!(state,"P0003"|"22023"){return None}
 if kind==Some("penyesuaian"){if let Some(f)=action_refusal(message){return Some(f)}}
 let(field,text)=match message{
  "Adapter penyesuaian, fence worker, periode dan bukti katalog belum disahkan"=>return Some(Failure{code:"unavailable",field:String::new(),message:"Penyesuaian aset belum tersedia."}),
  // The origin check fixes verification and disposal itself; only the choice can fail here.
  "Aset asal tidak tersedia untuk penyesuaian"=>("eligibility.depreciation_choice","Penyusutan aset ini belum ditentukan. Pilih Dengan Penyusutan atau Tanpa Penyusutan lebih dahulu. Dengan Penyusutan juga memerlukan akun beban dan akumulasi penyusutan."),
  "Aset sudah diretur; gunakan rekonsiliasi retur asli"=>("eligibility.returned","Aset ini sudah diretur, sehingga penyesuaian baru tidak tersedia."),
  "Koreksi rencana asal harus diselesaikan berjejak sebelum revisi"=>("eligibility.depreciation_reversal","Penyusutan aset ini memiliki pembalik. Penyesuaian setelah pembalik belum didukung."),
  "Pengakuan asal dan jurnalnya belum terverifikasi"=>("eligibility.recognition","Penyesuaian memerlukan tepat satu pengakuan aset aktif yang cocok dengan jurnalnya. Syarat ini belum terpenuhi."),
  "Akun pengakuan asal berubah"=>("eligibility.accounts","Akun aset saat ini berbeda dari akun pada jurnal pengakuannya. Periksa akun aset."),
  "Profil akun asal tidak tersedia"|"Pemetaan akun asal belum lengkap"=>("eligibility.accounts","Akun aset belum dipetakan lengkap. Lengkapi akun aset lebih dahulu."),
  "Pemetaan akumulasi dan beban tidak lengkap"|"Pemetaan akun harus eksplisit atau kosong berpasangan"|"Akumulasi historis memerlukan akun yang terbukti"=>("eligibility.accounts","Akun beban dan akumulasi penyusutan belum dipetakan lengkap. Lengkapi akun aset lebih dahulu."),
  "Rencana asal tidak lengkap atau berubah"|"Ordinal, akumulasi dan sumber jadwal asal tidak cocok"|"Receipt jadwal asal tidak cocok dengan jurnal"|"Akumulasi asal tanpa rencana perlu rekonsiliasi, bukan asumsi saldo awal"=>("eligibility.depreciation_schedule","Jadwal dan jurnal penyusutan aset ini belum cocok. Periksa riwayat penyusutan sebelum menyesuaikan aset."),
  // An unrecognized refusal proves no cause: state only that the read is unverified.
  _ if kind==Some("buku_penyesuaian")=>return Some(Failure{code:"unavailable",field:UNVERIFIED.into(),message:"Pembacaan penyesuaian aset belum dapat diverifikasi. Coba muat ulang; jika tetap gagal, hubungi admin."}),
  _ if kind==Some("penyesuaian")&&state=="P0003"=>return Some(Failure{code:"unavailable",field:UNVERIFIED.into(),message:"Pratinjau penyesuaian belum dapat diverifikasi. Tidak ada perubahan. Muat ulang; jika tetap gagal, hubungi admin."}),
  _=>return None};
 Some(Failure{code:"conflict",field:field.into(),message:text})
}
#[cfg(test)]mod tests{use super::{apply_refusal,diagnostic,read_refusal,UNVERIFIED};
 #[test]fn an_action_refusal_names_its_cause_and_only_a_changed_version_is_one(){
  for(text,code,field)in[("Komponen sudah dipisah atau dihentikan","conflict","input.jenis"),("Versi aset berubah; tinjau ulang","conflict","input.versi"),("Sumber sudah digunakan atau tidak mencukupi","insufficient_source","input.jumlah"),("Akun rugi pelepasan tidak sah","validation","input.akun_rugi"),("Rencana baru harus prospektif tanpa tanggal atau histori otomatis","validation","input.mulai"),("Periode tanggal efektif tertutup atau tidak tersedia","period_closed","input.efektif")]{
   for f in[read_refusal(Some("penyesuaian"),"P0003",text).unwrap(),apply_refusal("P0003",text).unwrap()]{assert_eq!((f.code,f.field.as_str()),(code,field));assert!(!f.message.contains(text));}
   assert!(apply_refusal("40001",text).is_none());assert!(read_refusal(Some("penyesuaian"),"40001",text).is_none());}
  let f=read_refusal(Some("penyesuaian"),"P0003","private diagnostic").unwrap();assert_eq!((f.code,f.field.as_str()),("unavailable",UNVERIFIED));assert!(!f.message.contains("private"));
  assert!(apply_refusal("P0003","private diagnostic").is_none());
 }
 #[test]fn refusals_name_the_unmet_requirement_and_never_the_private_text(){
  for(text,field)in[("Aset asal tidak tersedia untuk penyesuaian","eligibility.depreciation_choice"),("Aset sudah diretur; gunakan rekonsiliasi retur asli","eligibility.returned"),("Pemetaan akumulasi dan beban tidak lengkap","eligibility.accounts"),("Pengakuan asal dan jurnalnya belum terverifikasi","eligibility.recognition"),("Rencana asal tidak lengkap atau berubah","eligibility.depreciation_schedule")]{
   let f=read_refusal(Some("buku_penyesuaian"),"P0003",text).unwrap();assert_eq!((f.code,f.field.as_str()),("conflict",field));assert!(!f.message.contains(text));}
 }
 #[test]fn an_unknown_refusal_claims_no_cause_and_keeps_its_text_private(){
  for state in["P0003","22023"]{let f=read_refusal(Some("buku_penyesuaian"),state,"private diagnostic").unwrap();
   assert_eq!((f.code,f.field.as_str()),("unavailable",UNVERIFIED));assert_eq!(f.message,"Pembacaan penyesuaian aset belum dapat diverifikasi. Coba muat ulang; jika tetap gagal, hubungi admin.");}
  let line=diagnostic("trace-1",Some("buku_penyesuaian"),"P0003",&format!("private\ndiagnostic{}","x".repeat(400)));
  assert!(!line.contains('\n'));let v:serde_json::Value=serde_json::from_str(&line).unwrap();
  assert_eq!((v["request_id"].as_str(),v["sqlstate"].as_str()),(Some("trace-1"),Some("P0003")));assert!(v["message"].as_str().unwrap().starts_with("private diagnostic"));assert_eq!(v["message"].as_str().unwrap().chars().count(),300);
 }
 #[test]fn real_concurrency_access_and_service_failures_are_not_eligibility(){
  for state in["40001","40P01","55P03","42501","P0002","57014"]{assert!(read_refusal(Some("buku_penyesuaian"),state,"Aset asal tidak tersedia untuk penyesuaian").is_none());}
  assert!(read_refusal(Some("penyesuaian"),"22023","private diagnostic").is_none());
  assert_eq!(read_refusal(Some("buku_penyesuaian"),"P0003","Adapter penyesuaian, fence worker, periode dan bukti katalog belum disahkan").unwrap().code,"unavailable");
 }
}
pub const READ_SQL:&str="SELECT lajur.snapshot_perolehan_aset62(($2::jsonb->>'acquisition_id')::uuid,NULL::uuid,$1::text,coalesce($2::jsonb->'input','{}'::jsonb),NULL::uuid)";
pub const OPTIONS:&str="sumber_penyesuaian";
/// The same options, each with its Purchase number. The canonical reader alone decides
/// which sources exist; the join only names them, within the caller's company.
pub const OPTIONS_SQL:&str="WITH o AS MATERIALIZED(SELECT lajur.snapshot_perolehan_aset62(($2::jsonb->>'acquisition_id')::uuid,NULL::uuid,$1::text,coalesce($2::jsonb->'input','{}'::jsonb),NULL::uuid)v)SELECT o.v||jsonb_build_object('sources',(SELECT coalesce(jsonb_agg(s.value||jsonb_build_object('number',d.nomor)ORDER BY s.ordinality),'[]')FROM jsonb_array_elements(o.v->'sources')WITH ORDINALITY s LEFT JOIN lajur.dokumen_pembelian65 d ON d.perusahaan_id=(SELECT k.perusahaan_id FROM lajur.konteks()k)AND d.id::text=s.value->'source_identity'->>'document_id'))FROM o";
pub const HISTORY_SQL:&str="SELECT lajur.baca_riwayat_penyesuaian80(($2::jsonb->>'acquisition_id')::uuid,$2::jsonb->'input')WHERE $1::text='riwayat_penyesuaian'";
// Command targets the asset identity returned by the canonical read. The writer
// checks tenant, locked financial fingerprint and global nonce. Do not invoke
// the RR/RO book reader inside this READ COMMITTED write transaction.
pub const APPLY_SQL:&str=r#"SELECT jsonb_build_object('company_id',$1::jsonb->'company_id','asset_id',$1::jsonb->'asset_id','request_id',$1::jsonb->'request_id','receipt_id',lajur.simpan_aset_register62(($1::jsonb->>'asset_id')::uuid,0,($1::jsonb->>'request_id')::uuid,'penyesuaian',jsonb_build_object('input',$1::jsonb->'input','fingerprint',$1::jsonb->'fingerprint')))"#;
