//! One genuine-principal connection per request, no SET ROLE or shared session.
//! Initial bound: at most two connections in this process. Measure TLS cost
//! before adding a role pool; SQL/journal integrity does not depend on pooling.
use crate::{
    business::models::{Actor, Failure, Id},
    config::Database,
};
use laravel::db::sqlx::{
    self, Connection, PgConnection, Row,
    postgres::{PgConnectOptions, PgSslMode},
    types::Json,
};
use serde::de::DeserializeOwned;
use serde_json::Value;
use std::{sync::Arc, time::Duration};
use tokio::{
    sync::Semaphore,
    time::{Instant, timeout, timeout_at},
};

/// Filled only from reviewed native migration calibration. No env override.
pub const REGISTRY_SHA: Option<&str> = Some("e82f7354c3682c0827bef13caf17af126471082d6ebc89da75ab1542e7b16c84");
/// The receipt reader decides the order and its quantities; the price is read
/// from that very revision.
const ORDER_SQL: &str = include_str!("receiving_order.sql");
pub type StartGuard = Arc<dyn Fn() -> Result<(), Failure> + Send + Sync>;
pub struct DbIdentity {
    actor: Id,
    company: Id,
    principal: String,
    principal_oid: u32,
    trace: Option<Id>,
}
impl DbIdentity {
    pub(crate) fn new(actor: Id, company: Id, principal: String, principal_oid: u32) -> Self {
        Self {
            actor,
            company,
            principal,
            principal_oid,
            trace: None,
        }
    }
    /// Correlates a private diagnostic with the response; it grants nothing.
    pub(crate) fn traced(mut self, trace: Id) -> Self {
        self.trace = Some(trace);
        self
    }
}
pub struct Dao {
    config: Arc<Database>,
    budget: Arc<Semaphore>,
}
#[derive(Clone, Copy)]
pub enum Rpc {
    Read,
    Preview,
    Apply,
    PurchaseRead,
    PurchaseDocumentsRead,
    AssetDocumentsRead,
    PurchasePaymentsRead,
    ExpensesRead,
    CashBankRead,
    AssetRegisterRead,
    SalesDocumentsRead,
    PurchasePreview,
    PurchaseApply,
    AdvanceRead,
    AdvancePreview,
    AdvanceApply,
    AdvanceCancel,
    SupplierMoneyRead,
    SupplierMoneyPreview,
    SupplierMoneyApply,
    SupplierMoneyCancel,
    ConversionAvailabilityRead,
    LotConversionRead,
    LotConversionPreview,
    LotConversionApply,
    LotConversionCancel,
    SalesReturnRead,
    SalesReturnPreview,
    SalesReturnApply,
    SalesReturnStatus,
    ClosingPreviewRead,
    PeriodControlRead,
    PeriodControlApply,
    AssetAdjustmentRead,
    AssetAdjustmentApply,
    CanonicalReportsRead,
    PurchaseDefaultsApply,
    SupplierCreditDefaultRead,
    SupplierCreditDefaultApply,
    PurchasePolicyRead,
    PurchasePolicyApply,
    PurchasePolicyStatus,
}
impl Rpc {
    pub(super) fn writing(self)->bool {matches!(self,Self::PurchaseDefaultsApply|Self::SupplierCreditDefaultApply|Self::PurchasePolicyApply|Self::Apply|Self::PurchaseApply|Self::AdvanceApply|Self::AdvanceCancel|Self::SupplierMoneyApply|Self::SupplierMoneyCancel|Self::LotConversionApply|Self::LotConversionCancel|Self::SalesReturnApply|Self::PeriodControlApply|Self::AssetAdjustmentApply)}
}
pub fn unavailable() -> Failure {
    Failure {
        code: "unavailable",
        field: String::new(),
        message: "Penerimaan Barang belum tersedia; tidak ada perubahan dikonfirmasi.",
    }
}
fn unavailable_for(rpc: Rpc) -> Failure {
    match rpc {
        Rpc::PurchasePaymentsRead=>Failure{code:"unavailable",field:String::new(),message:"Ringkasan pembayaran belum dapat dimuat. Coba lagi."},
        Rpc::AssetRegisterRead=>Failure{code:"unavailable",field:String::new(),message:"Daftar Aset Tetap belum dapat dimuat. Coba lagi."},
        Rpc::CashBankRead=>Failure{code:"unavailable",field:String::new(),message:"Data Kas & Bank belum dapat dimuat. Coba lagi."},
        Rpc::ExpensesRead=>Failure{code:"unavailable",field:String::new(),message:"Daftar Biaya belum dapat dimuat. Coba lagi."},
        Rpc::SalesDocumentsRead=>Failure{code:"unavailable",field:String::new(),message:"Daftar Penjualan belum dapat dimuat. Coba lagi."},
        Rpc::AssetDocumentsRead=>Failure{code:"unavailable",field:String::new(),message:"Daftar Pembelian Aset belum dapat dimuat. Coba lagi."},
        Rpc::PurchaseDocumentsRead=>Failure{code:"unavailable",field:String::new(),message:"Daftar Penawaran dan Pemesanan belum dapat dimuat. Coba lagi."},
        Rpc::PurchaseDefaultsApply|Rpc::SupplierCreditDefaultRead|Rpc::SupplierCreditDefaultApply|Rpc::PurchasePolicyRead|Rpc::PurchasePolicyApply|Rpc::PurchasePolicyStatus=>Failure{code:"unavailable",field:String::new(),message:"Pengaturan Pembelian belum tersedia; hasil Simpan belum dikonfirmasi."},
        Rpc::AssetAdjustmentRead|Rpc::AssetAdjustmentApply=>Failure{code:"unavailable",field:String::new(),message:"Penyesuaian aset belum tersedia. Tidak ada perubahan dikonfirmasi."},
        Rpc::PeriodControlRead|Rpc::PeriodControlApply => Failure{code:"unavailable",field:String::new(),message:"Kontrol periode belum tersedia. Tidak ada perubahan dikonfirmasi."},
        Rpc::CanonicalReportsRead=>Failure{code:"unavailable",field:String::new(),message:"Laporan belum tersedia. Tidak ada perubahan buku."},
        Rpc::ClosingPreviewRead => Failure {code:"unavailable",field:String::new(),message:"Pratinjau Tutup Buku belum dapat dibaca. Tidak ada perubahan buku."},
        Rpc::SalesReturnRead|Rpc::SalesReturnPreview|Rpc::SalesReturnApply|Rpc::SalesReturnStatus => Failure {code:"unavailable",field:String::new(),message:"Retur Pengiriman belum tersedia; tidak ada perubahan dikonfirmasi."},
        Rpc::ConversionAvailabilityRead => Failure {code:"unavailable",field:String::new(),message:"Stok siap belum dapat diperiksa. Jumlah belum diketahui; coba lagi."},
        Rpc::LotConversionRead | Rpc::LotConversionPreview | Rpc::LotConversionApply | Rpc::LotConversionCancel => Failure { code: "unavailable", field: String::new(), message: "Konversi per lot belum tersedia; tidak ada perubahan dikonfirmasi." },
        Rpc::SupplierMoneyRead | Rpc::SupplierMoneyPreview | Rpc::SupplierMoneyApply | Rpc::SupplierMoneyCancel => Failure { code: "unavailable", field: String::new(), message: "Transaksi pemasok belum tersedia; tidak ada perubahan dikonfirmasi." },
        _ => unavailable(),
    }
}
fn known_business_message(message: &str) -> Option<Failure> {
    let (code,field,text) = match message {
        "Pemetaan sudah berubah; periksa versi terbaru" => ("conflict","base_revision","Pemetaan sudah berubah. Muat pemetaan terbaru sebelum menyimpan."),
        "Akun DP harus aktif terinci, bukan Kas, Piutang, atau kontrol Persediaan" => ("validation","advance_account","Pilih akun aset terinci yang aktif untuk uang muka pemasok; bukan Kas, Piutang, atau Persediaan."),
        "Default Pembelian harus memakai akun aktif terinci milik perusahaan ini" => ("validation","payable_account","Pilih akun DP aset debit dan akun utang liabilitas kredit yang aktif, terinci, dan milik perusahaan ini."),
        "Pilih akun aset aktif yang terpisah dari kas, persediaan, piutang pelanggan, utang dan pajak" => ("validation","credit_account","Pilih akun aset aktif yang terpisah dari kas, persediaan, piutang pelanggan, utang dan pajak."),
        "Pemetaan akun Pembelian tidak sah" => ("validation","advance_account","Pemetaan akun Pembelian tidak sah."),
        "Refund melebihi sisa DP sumber" => ("insufficient_source","input.amount_minor","Refund melebihi sisa DP sumber."),
        "Alokasi melebihi sisa salah satu tagihan" => ("insufficient_source","input.allocations","Salah satu alokasi melebihi sisa tagihan; periksa rincian tagihan."),
        "Koreksi refund tetap memakai DP asal" => ("conflict","input.source","Koreksi refund tetap memakai DP asal."),
        "Koreksi tidak memindahkan pemasok" => ("conflict","input.supplier_id","Koreksi tidak memindahkan pemasok."),
        "DP mempunyai refund aktif; koreksi atau hapus refund terlebih dahulu" => ("conflict","source","DP mempunyai refund aktif; koreksi atau hapus refund terlebih dahulu."),
        "Satu pembayaran maksimal 49 akun utang berbeda" => ("validation","input.allocations","Satu pembayaran maksimal 49 akun utang berbeda."),
        "Pilih Barang aktif berprofil persediaan milik perusahaan" =>
            ("validation","input.items","Barang pada Pemesanan memerlukan profil persediaan aktif. Lengkapi akun persediaan dan HPP pada Produk, lalu periksa kembali penerimaan."),
        "Tanggal harus berada dalam tepat satu periode terbuka; tanggal asli tidak digeser" =>
            ("period_closed","input.received_on","Tanggal harus berada dalam periode terbuka. Tanggal asli tidak digeser."),
        "Jumlah diterima melebihi sisa Pesanan" =>
            ("insufficient_source","input.items","Jumlah tiba melebihi sisa Pemesanan. Periksa jumlah per barang."),
        "Biaya satuan telah terikat ke basis Pesanan. Koreksi harga basis belum tersedia; nilai lama tidak ditimpa" |
        "Biaya per satuan harus sama dengan basis pengakuan sebelumnya pada baris Pesanan" =>
            ("conflict","input.recognition.costs","Biaya per satuan harus mengikuti dasar pengakuan sebelumnya. Koreksi harga dasar belum tersedia."),
        "Ada pemakaian atau aktivitas stok berikutnya; koreksi berantai belum tersedia" |
        "Ada pengakuan berikutnya pada basis Pesanan ini; koreksi urutan berikut lebih dahulu" =>
            ("stock_dependency","","Ada aktivitas stok atau pengakuan berikutnya. Koreksi berantai belum tersedia; transaksi ini belum diubah."),
        "Akun barang belum ditagih harus terpisah dari persediaan, HPP, kas, pajak dan utang faktur" |
        "Akun barang diterima belum ditagih harus terpisah dari akun kontrol utang pemasok dan pajak, termasuk historinya" =>
            ("validation","input.recognition.grni_account","Pilih akun barang diterima belum ditagih yang terpisah dari persediaan, kas, HPP, pajak dan utang tagihan."),
        "Jumlah melampaui sisa sumber yang tersedia" =>
            ("insufficient_source","input.items","Jumlah melampaui sisa sumber. Periksa jumlah per barang dan pratinjau terbaru."),
        "Metode biaya persediaan belum aktif; retur tidak menebak nilai stok" =>
            ("stock_dependency","input.items","Metode biaya persediaan belum aktif. Retur belum disimpan; nilai stok tidak ditebak."),
        "Kredit pemasok berbeda dari biaya stok keluar. Alur selisih biaya belum tersedia; tidak ada perubahan disimpan" =>
            ("stock_dependency","input.items","Kredit pemasok berbeda dari biaya stok keluar. Penanganan selisih biaya belum tersedia; tidak ada perubahan disimpan."),
        "Stok gudang tidak cukup untuk barang yang diretur" =>
            ("insufficient_source","input.items","Stok gudang tidak cukup untuk jumlah yang diretur."),
        "Tagihan memiliki riwayat pembayaran; pembayaran tidak dipindahkan atau dihapus otomatis" =>
            ("conflict","","Tagihan memiliki riwayat pembayaran. Tangani pembayaran melalui riwayatnya sebelum mengoreksi tagihan; alokasi tidak dipindahkan otomatis."),
        "Dokumen memiliki riwayat lanjutan; tangani transaksi terkait dahulu" =>
            ("conflict","","Dokumen memiliki transaksi lanjutan. Buka riwayat dan tangani transaksi terkait dahulu."),
        "Pilih akun laba pelepasan aktif yang terpisah dari akun kontrol" =>
            ("validation","input.gain_account","Kredit pemasok melebihi nilai buku unit. Pilih akun laba pelepasan yang aktif, terinci, dan terpisah dari akun lain pada retur ini."),
        "Refund melampaui kredit pemasok tersedia" =>
            ("insufficient_source","input.amount_minor","Refund melampaui kredit pemasok yang masih tersedia."),
        "Ada aktivitas stok setelah retur asal; koreksi berantai belum tersedia" =>
            ("stock_dependency","","Ada aktivitas stok setelah retur asal. Koreksi berantai belum tersedia; transaksi belum diubah."),
        "Jumlah melebihi sisa DP sumber" => ("insufficient_source","input.amount_minor","Jumlah melebihi sisa DP sumber. Periksa DP yang dipilih."),
        "Jumlah melebihi sisa tagihan tujuan" => ("insufficient_source","input.amount_minor","Jumlah melebihi sisa utang tagihan setelah pembayaran dan alokasi lain."),
        "DP masih terpakai; hapus atau koreksi alokasi dahulu" => ("conflict","","DP masih dialokasikan. Buka riwayat alokasi dan tangani alokasinya dahulu."),
        "Koreksi memakai tanggal asal; tidak memindahkan periode" => ("conflict","input.date","Koreksi memakai tanggal asal. Tanggal dan periode tidak dipindahkan diam-diam."),
        "Sumber, saldo atau periode berubah. Periksa dampak terbaru; isian tetap" => ("conflict","","Sumber, saldo atau periode berubah. Periksa dampak terbaru; isian tetap."),
        _ => return None,
    };
    Some(Failure{code,field:field.into(),message:text})
}
fn failure(error: &sqlx::Error, writing: bool) -> Failure {
    if let Some(db) = error.as_database_error() {
        if matches!(db.code().as_deref(),Some("22023"|"P0003"|"40001")) {if let Some(known)=known_business_message(db.message()){return known;}}
        return match db.code().as_deref() {
            Some("42501") => Failure::forbidden(),
            Some("P0002") => Failure {code:"not_found",field:String::new(),message:"Dokumen atau status permintaan belum ditemukan."},
            Some("22023" | "22P02" | "22007" | "22008") => {
                Failure::invalid("input", "Periksa isian, satuan dan kelengkapan dokumen.")
            }
            Some("P0003" | "40001" | "40P01" | "55P03" | "23505") => Failure {
                code: "conflict",
                field: String::new(),
                message: "Sumber, saldo atau versi berubah. Muat ulang rincian sebelum mencoba lagi.",
            },
            _ => unavailable(),
        };
    }
    if writing {
        Failure {
            code: "write_unknown",
            field: String::new(),
            message: "Hasil Simpan belum dapat dipastikan. Periksa status permintaan yang sama sebelum mencoba lagi.",
        }
    } else {
        unavailable()
    }
}
impl Dao {
    pub fn new(config: Arc<Database>) -> Self {
        Self {
            config,
            budget: Arc::new(Semaphore::new(2)),
        }
    }
    pub async fn call<T: DeserializeOwned>(
        &self,
        identity: &DbIdentity,
        guard: &StartGuard,
        actor: &Actor,
        rpc: Rpc,
        kind: Option<&str>,
        payload: Value,
    ) -> Result<T, Failure> {
        if identity.actor != actor.id || identity.company != actor.company || !actor.company_admin {
            return Err(Failure::forbidden());
        }
        guard()?;
        let reports=matches!(rpc,Rpc::CanonicalReportsRead);
        let asset_adjustment=matches!(rpc,Rpc::AssetAdjustmentRead|Rpc::AssetAdjustmentApply);
        let period_control=matches!(rpc,Rpc::PeriodControlRead|Rpc::PeriodControlApply);
        let closing=matches!(rpc,Rpc::ClosingPreviewRead);
        let purchasing=matches!(rpc,Rpc::AssetRegisterRead|Rpc::CashBankRead|Rpc::PurchasePaymentsRead|Rpc::PurchaseDocumentsRead|Rpc::AssetDocumentsRead|Rpc::ExpensesRead|Rpc::SalesDocumentsRead|Rpc::PurchaseRead|Rpc::PurchasePreview|Rpc::PurchaseApply);
        let receipt77=purchasing&&(matches!(kind,Some("asset_receipt_context"|"asset_receipt_choices"))||payload.get("kind").and_then(Value::as_str)==Some("asset_receipt_recognition"));
        let advances=matches!(rpc,Rpc::AdvanceRead|Rpc::AdvancePreview|Rpc::AdvanceApply|Rpc::AdvanceCancel);
        let supplier_money=matches!(rpc,Rpc::PurchaseDefaultsApply|Rpc::SupplierCreditDefaultRead|Rpc::SupplierCreditDefaultApply|Rpc::PurchasePolicyRead|Rpc::PurchasePolicyApply|Rpc::PurchasePolicyStatus|Rpc::SupplierMoneyRead|Rpc::SupplierMoneyPreview|Rpc::SupplierMoneyApply|Rpc::SupplierMoneyCancel);
        let lot_conversion=matches!(rpc,Rpc::LotConversionRead|Rpc::LotConversionPreview|Rpc::LotConversionApply|Rpc::LotConversionCancel);
        let conversion_availability=matches!(rpc,Rpc::ConversionAvailabilityRead);
        let sales_return=matches!(rpc,Rpc::SalesReturnRead|Rpc::SalesReturnPreview|Rpc::SalesReturnApply|Rpc::SalesReturnStatus);
        let unavailable=||unavailable_for(rpc);
        let expected = (if receipt77 {super::asset_receipt::REGISTRY_SHA}else if reports {super::canonical_reports::REGISTRY_SHA}else if asset_adjustment {super::asset_adjustment::REGISTRY_SHA}else if period_control {super::period_control::REGISTRY_SHA}else if closing {super::closing_preview::REGISTRY_SHA}else if conversion_availability {super::conversion_availability::REGISTRY_SHA}else if sales_return {super::sales_returns::REGISTRY_SHA}else if lot_conversion {super::lot_conversion::REGISTRY_SHA}else if supplier_money {super::supplier_money::REGISTRY_SHA}else if advances {super::advances::REGISTRY_SHA}else if purchasing {super::purchasing::REGISTRY_SHA}else{REGISTRY_SHA})
            .filter(|v| {
                v.len() == 64
                    && v.bytes()
                        .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
            })
            .ok_or_else(unavailable)?;
        #[cfg(test)]
        if self.config.block_connections_in_unit_tests {return Err(unavailable());}
        let _permit = timeout(Duration::from_secs(2), self.budget.clone().acquire_owned())
            .await
            .map_err(|_| unavailable())?
            .map_err(|_| unavailable())?;
        guard()?;
        let options = PgConnectOptions::new_without_pgpass()
            .host(&self.config.host)
            .port(5432)
            .database(&self.config.name)
            .username(&identity.principal)
            .password(self.config.password(&identity.principal)?)
            .ssl_mode(PgSslMode::VerifyFull)
            .ssl_root_cert(&self.config.ca)
            // Queries read few rows, but row policies inflate their estimates:
            // compiling them takes seconds longer than running them.
            .options([("jit", "off")]);
        let mut connection = timeout(Duration::from_secs(3), PgConnection::connect_with(&options))
            .await
            .map_err(|_| unavailable())?
            .map_err(|_| unavailable())?;
        guard()?;
        let writing = rpc.writing();
        // A server-side statement timeout cannot bound network blackholes.
        // Cancellation drops this dedicated session; it is never reused.
        let deadline = Instant::now() + Duration::from_secs(6);
        let mut commit_started = false;
        let outcome=timeout_at(deadline,async {
        let begin=if writing {"BEGIN ISOLATION LEVEL READ COMMITTED READ WRITE"}else{"BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY"};
        let mut tx=connection.begin_with(begin).await.map_err(|_|unavailable())?;
        let work=async {
            sqlx::query("SET LOCAL statement_timeout='4000ms'").execute(&mut *tx).await.map_err(|e|failure(&e,false))?;
            sqlx::query("SET LOCAL lock_timeout='1000ms'").execute(&mut *tx).await.map_err(|e|failure(&e,false))?;
            sqlx::query("SET LOCAL idle_in_transaction_session_timeout='5000ms'").execute(&mut *tx).await.map_err(|e|failure(&e,false))?;
            let rows=sqlx::query("SELECT session_user::text AS login,current_user::text AS effective,r.oid::bigint AS role_oid,r.rolcanlogin,r.rolsuper,r.rolbypassrls,k.pengguna_id::text AS actor,k.perusahaan_id::text AS company FROM lajur.konteks() k JOIN pg_catalog.pg_roles r ON r.rolname=session_user LIMIT 2")
                .fetch_all(&mut *tx).await.map_err(|_|Failure::forbidden())?;
            let valid=rows.len()==1&&{
                let r=&rows[0];
                r.try_get::<String,_>("login").ok().as_deref()==Some(identity.principal.as_str())
                &&r.try_get::<String,_>("effective").ok().as_deref()==Some(identity.principal.as_str())
                &&r.try_get::<i64,_>("role_oid").ok()==Some(i64::from(identity.principal_oid))
                &&r.try_get::<bool,_>("rolcanlogin").ok()==Some(true)
                &&r.try_get::<bool,_>("rolsuper").ok()==Some(false)
                &&r.try_get::<bool,_>("rolbypassrls").ok()==Some(false)
                &&r.try_get::<String,_>("actor").ok().as_deref()==Some(identity.actor.as_str())
                &&r.try_get::<String,_>("company").ok().as_deref()==Some(identity.company.as_str())
            };
            if !valid {return Err(Failure::forbidden());}
            let present:bool=sqlx::query_scalar(if receipt77 {super::asset_receipt::PRESENT_SQL}else if reports {super::canonical_reports::PRESENT_SQL}else if asset_adjustment {super::asset_adjustment::PRESENT_SQL}else if period_control {super::period_control::PRESENT_SQL}else if closing {super::closing_preview::PRESENT_SQL}else if conversion_availability {super::conversion_availability::PRESENT_SQL}else if sales_return {super::sales_returns::PRESENT_SQL}else if lot_conversion {super::lot_conversion::PRESENT_SQL}else if supplier_money {super::supplier_money::PRESENT_SQL}else if advances {super::advances::PRESENT_SQL}else if purchasing {super::purchasing::PRESENT_SQL}else{"SELECT to_regprocedure('lajur.registri_penerimaan68()')IS NOT NULL"})
                .fetch_one(&mut *tx).await.map_err(|_|unavailable())?;
            if !present{return Err(unavailable());}
            let observed:String=sqlx::query_scalar(if receipt77 {super::asset_receipt::REGISTRY_SQL}else if reports {super::canonical_reports::REGISTRY_SQL}else if asset_adjustment {super::asset_adjustment::REGISTRY_SQL}else if period_control {super::period_control::REGISTRY_SQL}else if closing {super::closing_preview::REGISTRY_SQL}else if conversion_availability {super::conversion_availability::REGISTRY_SQL}else if sales_return {super::sales_returns::REGISTRY_SQL}else if lot_conversion {super::lot_conversion::REGISTRY_SQL}else if supplier_money {super::supplier_money::REGISTRY_SQL}else if advances {super::advances::REGISTRY_SQL}else if purchasing {super::purchasing::REGISTRY_SQL}else{"SELECT lajur.registri_penerimaan68()"}).fetch_one(&mut *tx).await.map_err(|_|unavailable())?;
            if observed!=expected{return Err(unavailable());}
            guard()?;
            let result:Json<Value>=match rpc {
                Rpc::PurchaseDefaultsApply=>sqlx::query_scalar("SELECT lajur.simpan_akun_pembelian_default77(($1::jsonb->>'request_id')::uuid,($1::jsonb->>'base_revision')::integer,$1::jsonb->>'advance_account',$1::jsonb->>'payable_account',$1::jsonb->>'reason')").bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::SupplierCreditDefaultRead=>sqlx::query_scalar("WITH d AS MATERIALIZED (SELECT lajur.akun_kredit_pemasok_default78() v) SELECT v||jsonb_build_object('issue',CASE WHEN v->>'revision'='0' THEN 'setup_required' WHEN (v->>'valid')::boolean THEN NULL WHEN EXISTS(SELECT FROM lajur.rekening r WHERE r.perusahaan_id=(v->>'company_id')::uuid AND r.kode=v->'account'->>'value' AND NOT r.aktif) THEN 'inactive' ELSE 'invalid' END) FROM d").fetch_one(&mut *tx).await,
                Rpc::SupplierCreditDefaultApply=>sqlx::query_scalar("SELECT lajur.simpan_akun_kredit_pemasok_default78(($1::jsonb->>'request_id')::uuid,($1::jsonb->>'base_revision')::integer,$1::jsonb->>'credit_account',$1::jsonb->>'reason')").bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::PurchasePolicyRead=>sqlx::query_scalar("SELECT lajur.baca_kebijakan_pembelian77()").fetch_one(&mut *tx).await,
                Rpc::PurchasePolicyApply=>sqlx::query_scalar("SELECT lajur.simpan_kebijakan_pembelian77(($1::jsonb->>'request_id')::uuid,($1::jsonb->>'base_revision')::integer,($1::jsonb->>'order_required')::boolean,$1::jsonb->>'reason')").bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::PurchasePolicyStatus=>sqlx::query_scalar("WITH result AS MATERIALIZED (SELECT lajur.baca_permintaan_kebijakan_pembelian77(($1::jsonb->>'request_id')::uuid) s) SELECT CASE WHEN s->>'status'='not_found' THEN s||jsonb_build_object('policy',lajur.baca_kebijakan_pembelian77()) ELSE s END FROM result").bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::CanonicalReportsRead=>sqlx::query_scalar(super::canonical_reports::READ_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::AssetAdjustmentRead=>sqlx::query_scalar(if kind==Some(super::asset_adjustment::HISTORY){super::asset_adjustment::HISTORY_SQL}else if kind==Some(super::asset_adjustment::OPTIONS){super::asset_adjustment::OPTIONS_SQL}else{super::asset_adjustment::READ_SQL}).bind(kind.ok_or_else(unavailable)?).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::AssetAdjustmentApply=>sqlx::query_scalar(super::asset_adjustment::APPLY_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::PeriodControlRead=>sqlx::query_scalar(super::period_control::READ_SQL).bind(kind.ok_or_else(unavailable)?).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::PeriodControlApply=>sqlx::query_scalar(super::period_control::APPLY_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::ClosingPreviewRead=>sqlx::query_scalar(super::closing_preview::SNAPSHOT_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::Read=>sqlx::query_scalar(if kind==Some("order"){ORDER_SQL}else{"SELECT lajur.baca_penerimaan_barang68($1::text,$2::jsonb)"}).bind(kind.ok_or_else(unavailable)?).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::Preview=>sqlx::query_scalar("SELECT lajur.pratinjau_penerimaan_barang68($1::jsonb)").bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::Apply=>sqlx::query_scalar("SELECT lajur.simpan_penerimaan_barang68($1::jsonb)").bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::AssetRegisterRead=>sqlx::query_scalar(super::asset_register::READ_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::CashBankRead=>{
                    let readable:Vec<String>=sqlx::query_scalar(super::cash_bank::READABLE_SQL).bind(super::cash_bank::optional()).fetch_one(&mut *tx).await.map_err(|_|unavailable())?;
                    let query=kind.and_then(|kind|super::cash_bank::sql(kind,&readable)).ok_or_else(unavailable)?;
                    sqlx::query_scalar(sqlx::AssertSqlSafe(query)).bind(Json(payload)).fetch_one(&mut *tx).await
                },
                Rpc::ExpensesRead=>sqlx::query_scalar(kind.and_then(super::expenses::sql).ok_or_else(unavailable)?).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::SalesDocumentsRead=>sqlx::query_scalar(kind.and_then(super::sales_documents::sql).ok_or_else(unavailable)?).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::PurchasePaymentsRead=>sqlx::query_scalar(super::purchase_documents::PAYMENTS_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::AssetDocumentsRead=>sqlx::query_scalar(super::purchase_documents::ASSETS_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::PurchaseDocumentsRead=>sqlx::query_scalar(super::purchase_documents::READ_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::PurchaseRead=>sqlx::query_scalar(if kind==Some("asset_receipt_context"){super::asset_receipt::CONTEXT_SQL}else if kind==Some("asset_receipt_choices"){super::asset_receipt::CHOICES_SQL}else if kind==Some("documents"){super::purchasing::DOCUMENTS_SQL}else{super::purchasing::READ_SQL}).bind(kind.ok_or_else(unavailable)?).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::PurchasePreview=>sqlx::query_scalar(if receipt77{super::asset_receipt::PREVIEW_SQL}else{super::purchasing::PREVIEW_SQL}).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::PurchaseApply=>sqlx::query_scalar(if receipt77{super::asset_receipt::APPLY_SQL}else{super::purchasing::APPLY_SQL}).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::AdvanceRead=>sqlx::query_scalar(super::advances::READ_SQL).bind(kind.ok_or_else(unavailable)?).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::AdvancePreview=>sqlx::query_scalar(super::advances::PREVIEW_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::AdvanceApply=>sqlx::query_scalar(super::advances::APPLY_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::AdvanceCancel=>sqlx::query_scalar(super::advances::CANCEL_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::SupplierMoneyRead=>sqlx::query_scalar(super::supplier_money::READ_SQL).bind(kind.ok_or_else(unavailable)?).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::SupplierMoneyPreview=>sqlx::query_scalar(super::supplier_money::PREVIEW_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::SupplierMoneyApply=>sqlx::query_scalar(super::supplier_money::APPLY_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::SupplierMoneyCancel=>sqlx::query_scalar(super::supplier_money::CANCEL_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::SalesReturnRead=>sqlx::query_scalar(super::sales_returns::READ_SQL).bind(kind.ok_or_else(unavailable)?).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::SalesReturnPreview=>sqlx::query_scalar(super::sales_returns::PREVIEW_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::SalesReturnStatus=>sqlx::query_scalar(super::sales_returns::STATUS_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::SalesReturnApply=>sqlx::query_scalar(super::sales_returns::APPLY_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::ConversionAvailabilityRead=>sqlx::query_scalar(super::conversion_availability::READ_SQL).bind(kind.ok_or_else(unavailable)?).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::LotConversionRead=>sqlx::query_scalar(super::lot_conversion::READ_SQL).bind(kind.ok_or_else(unavailable)?).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::LotConversionPreview=>sqlx::query_scalar(super::lot_conversion::PREVIEW_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::LotConversionApply=>sqlx::query_scalar(super::lot_conversion::APPLY_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
                Rpc::LotConversionCancel=>sqlx::query_scalar(super::lot_conversion::CANCEL_SQL).bind(Json(payload)).fetch_one(&mut *tx).await,
            }.map_err(|e|{
                if matches!(rpc,Rpc::AssetAdjustmentRead) {if let Some(db)=e.as_database_error() {
                    let state=db.code().unwrap_or_default();
                    if let Some(known)=super::asset_adjustment::read_refusal(kind,&state,db.message()){
                        if known.field==super::asset_adjustment::UNVERIFIED {eprintln!("{}",super::asset_adjustment::diagnostic(identity.trace.as_ref().map_or("",Id::as_str),kind,&state,db.message()));}
                        return known;
                    }
                }}
                if matches!(rpc,Rpc::AssetAdjustmentApply) {if let Some(known)=e.as_database_error().and_then(|db|super::asset_adjustment::apply_refusal(&db.code().unwrap_or_default(),db.message())){return known;}}
                failure(&e,writing)
            })?;
            serde_json::from_value(result.0).map_err(|_|unavailable())
        }.await;
        match work {
            Ok(value)=>{commit_started=true;match tx.commit().await {
                Ok(())=>Ok(value),
                Err(error)=>Err(if writing {Failure{code:"write_unknown",field:String::new(),message:"Hasil commit belum dapat dipastikan. Periksa status permintaan yang sama."}}else{failure(&error,false)}),
            }},
            Err(error)=>{let _=tx.rollback().await;Err(error)},
        }
        }).await;
        let outcome = match outcome {
            Ok(result) => result,
            Err(_) => Err(if writing && commit_started {
                Failure {
                    code: "write_unknown",
                    field: String::new(),
                    message: "Hasil commit belum dapat dipastikan. Periksa status permintaan yang sama.",
                }
            } else {
                unavailable()
            }),
        };
        // Never put an errored/privileged/aborted session into another request.
        let _ = timeout(Duration::from_millis(250), connection.close()).await;
        outcome.map_err(|error| if error.code=="unavailable"&&error.field.is_empty() { unavailable_for(rpc) } else { error })
    }
}


#[cfg(test)]
mod failure_tests {
    use super::known_business_message;
    #[test]
    fn sales_return_command_requires_the_write_transaction_and_status_does_not() {
        use super::Rpc;
        assert!(Rpc::SalesReturnApply.writing());
        assert!(!Rpc::SalesReturnRead.writing());
        assert!(!Rpc::SalesReturnPreview.writing());
        assert!(!Rpc::SalesReturnStatus.writing());
        assert!(super::unavailable_for(Rpc::SalesReturnApply).message.starts_with("Retur Pengiriman"));
        assert_eq!(crate::persistence::dao::sales_returns::REGISTRY_SHA,Some("71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206"));
    }
    #[test]
    fn unavailable_message_uses_the_requested_module() {
        use super::{unavailable_for,Rpc};
        assert!(unavailable_for(Rpc::LotConversionRead).message.starts_with("Konversi per lot"));
        assert!(unavailable_for(Rpc::SupplierMoneyApply).message.starts_with("Transaksi pemasok"));
        assert!(unavailable_for(Rpc::Read).message.starts_with("Penerimaan Barang"));
    }
    #[test]
    fn only_explicit_business_messages_are_published() {
        let period=known_business_message("Tanggal harus berada dalam tepat satu periode terbuka; tanggal asli tidak digeser").unwrap();
        assert_eq!(period.code,"period_closed");
        let quantity=known_business_message("Jumlah diterima melebihi sisa Pesanan").unwrap();
        assert_eq!(quantity.code,"insufficient_source");
        assert_eq!(quantity.field,"input.items");
        let profile=known_business_message("Pilih Barang aktif berprofil persediaan milik perusahaan").unwrap();
        assert_eq!(profile.code,"validation");
        assert_eq!(profile.field,"input.items");
        assert!(known_business_message("private database diagnostic").is_none());
        assert!(known_business_message("Tanggal harus berada dalam tepat satu periode terbuka; tanggal asli tidak digeser SECRET").is_none());
    }
    #[test]
    fn purchasing_limits_are_clear_without_publishing_private_diagnostics(){
        let cost=known_business_message("Metode biaya persediaan belum aktif; retur tidak menebak nilai stok").unwrap();
        assert_eq!(cost.code,"stock_dependency");
        let gain=known_business_message("Pilih akun laba pelepasan aktif yang terpisah dari akun kontrol").unwrap();assert_eq!(gain.field,"input.gain_account");
        let refund=known_business_message("Refund melampaui kredit pemasok tersedia").unwrap();assert_eq!(refund.field,"input.amount_minor");
        assert!(known_business_message("Refund melampaui kredit pemasok tersedia INTERNAL SECRET").is_none());
    }
}

#[cfg(test)]mod conversion_availability_tests {
    #[test]fn stock_read_cannot_open_write_transaction(){assert!(!super::Rpc::ConversionAvailabilityRead.writing());}
}

#[cfg(test)]mod closing_preview_tests {#[test]fn closing_preview_rpc_is_never_a_writer(){assert!(!super::Rpc::ClosingPreviewRead.writing());}}

#[cfg(test)]mod period_control_tests{#[test]fn period_control_transaction_mode_and_verified_candidate_gate(){assert!(super::Rpc::PeriodControlApply.writing());assert!(!super::Rpc::PeriodControlRead.writing());assert_eq!(super::super::period_control::REGISTRY_SHA,Some("7819e3f47cb87bbea4f5ff5c17376f0b49ab243682d81d961afc5becedaf1a4a"));}}
