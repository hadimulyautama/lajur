//! Boundary validation only; no source balance, journal, tax or stock is supplied by the client.
use crate::business::{
    models::{Actor, Failure, Id, purchasing::Action, supplier_money::*},
    services::{
        financial_envelope::{self, Identity},
        input::{Day, minor, text},
    },
};
use crate::business::{
    models::{advances::Outcome, purchasing::Applied},
    ports::supplier_money::SupplierMoneyRepository,
};
use std::collections::BTreeSet;
pub struct SupplierMoney<R> {
    repository: R,
}
impl<R: SupplierMoneyRepository> SupplierMoney<R> {
    pub fn new(repository: R) -> Self {
        Self { repository }
    }
    pub async fn preview(&self, actor: &Actor, p: Command, today: Day) -> Result<Preview, Failure> {
        let p = validate(actor, p, today, false)?;
        self.repository.preview(actor, &p).await
    }
    pub async fn apply(&self, actor: &Actor, p: Command, today: Day) -> Result<Applied, Failure> {
        let p = validate(actor, p, today, true)?;
        self.repository.apply(actor, &p).await
    }
    pub async fn cancel(&self, actor: &Actor, p: Command, today: Day) -> Result<Outcome, Failure> {
        let p = validate(actor, p, today, true)?;
        self.repository.cancel(actor, &p).await
    }
    pub async fn read(&self, actor: &Actor, q: ReadQuery) -> Result<ReadReply, Failure> {
        let q = validate_read(actor, q)?;
        self.repository.read(actor, &q).await
    }
}
pub fn validate_read(actor: &Actor, q: ReadQuery) -> Result<ValidatedRead, Failure> {
    if !actor.company_admin || actor.company != q.company {
        return Err(Failure::forbidden());
    }
    if q.page == 0 || q.page > 100_000 || ![10, 20, 50, 100].contains(&q.per_page) {
        return Err(Failure::invalid(
            "page",
            "Pilih jumlah 10, 20, 50 atau 100 per halaman.",
        ));
    }
    text(&q.q, 120, false, "q")?;
    let single = matches!(q.kind, ReadKind::Detail | ReadKind::Request);
    let needs_id = single || q.kind == ReadKind::History;
    if needs_id != q.id.is_some() {
        return Err(Failure::invalid(
            "id",
            "Identitas tidak sesuai dengan operasi baca.",
        ));
    }
    if single && (q.page != 1 || q.per_page != 20) {
        return Err(Failure::invalid(
            "page",
            "Detail tunggal tidak menerima halaman tambahan.",
        ));
    }
    if q.kind == ReadKind::Invoices && q.supplier.is_none() {
        return Err(Failure::invalid(
            "supplier_id",
            "Pilih satu pemasok sebelum memilih tagihan.",
        ));
    }
    if q.supplier.is_some()
        && !matches!(
            q.kind,
            ReadKind::Advances | ReadKind::Invoices | ReadKind::Documents
        )
    {
        return Err(Failure::invalid(
            "supplier_id",
            "Filter pemasok tidak tersedia pada operasi ini.",
        ));
    }
    if q.document_kind == Some(Kind::SinglePayment) || q.document_kind.is_some() && q.kind != ReadKind::Documents {
        return Err(Failure::invalid(
            "kind",
            "Filter jenis hanya untuk daftar transaksi.",
        ));
    }
    if (single || q.kind == ReadKind::History) && !q.q.is_empty() {
        return Err(Failure::invalid(
            "q",
            "Pencarian tidak tersedia pada operasi ini.",
        ));
    }
    Ok(ValidatedRead(q))
}
pub const MAX_ALLOCATIONS: usize = 100;
pub const MAX_AMOUNT_MINOR: u64 = 100_000_000_000_000;
fn amount(value: &str, field: &str) -> Result<u64, Failure> {
    let n = minor(value, field)?;
    if n == 0 || n > MAX_AMOUNT_MINOR {
        return Err(Failure::invalid(
            field,
            "Jumlah harus positif dan tidak melampaui batas jurnal.",
        ));
    }
    Ok(n)
}
fn source_id(id: &Id, owned: [&Id; 3], field: &str) -> Result<(), Failure> {
    if owned.contains(&id) {
        return Err(Failure::invalid(
            field,
            "Identitas sumber tidak boleh memakai identitas dokumen baru.",
        ));
    }
    Ok(())
}
pub fn validate(
    actor: &Actor,
    p: Command,
    today: Day,
    writing: bool,
) -> Result<Validated, Failure> {
    financial_envelope::validate_identity(
        actor,
        Identity {
            company: &p.company_id,
            request: &p.request_id,
            event: &p.event_id,
            document: &p.document_id,
            revision: p.revision,
            action: p.action,
            reason: &p.reason,
        },
    )?;
    financial_envelope::validate_fingerprint(p.fingerprint.as_deref(), writing)?;
    if p.kind == Kind::SinglePayment && p.action == Action::Create {
        return Err(Failure::invalid("action", "Koreksi memerlukan pembayaran tunggal yang tersimpan."));
    }
    if p.action == Action::Delete {
        if p.input.is_some() {
            return Err(Failure::invalid(
                "input",
                "Hapus memakai transaksi yang tersimpan.",
            ));
        }
        return Ok(Validated(p));
    }
    let input = p
        .input
        .as_ref()
        .ok_or_else(|| Failure::invalid("input", "Lengkapi isian transaksi."))?;
    if matches!(
        (p.kind, input),
        (Kind::AdvanceRefund, Input::Payment(_)) | (Kind::BatchPayment | Kind::SinglePayment, Input::Refund(_))
    ) {
        return Err(Failure::invalid(
            "input",
            "Jenis isian tidak sesuai dengan transaksi.",
        ));
    }
    if Day::parse(input.date(), "input.date")? > today {
        return Err(Failure::invalid(
            "input.date",
            "Tanggal tidak boleh di masa depan.",
        ));
    }
    let total = amount(input.amount(), "input.amount_minor")?;
    text(input.cash(), 240, true, "input.cash_account")?;
    text(input.reference(), 240, p.kind != Kind::SinglePayment, "input.reference")?;
    let owned = [&p.request_id, &p.event_id, &p.document_id];
    match input {
        Input::Refund(v) => {
            source_id(
                &v.source.owner_document_id,
                owned,
                "input.source.owner_document_id",
            )?;
            source_id(
                &v.source.advance_event_id,
                owned,
                "input.source.advance_event_id",
            )?;
            if v.source.owner_document_id == v.source.advance_event_id {
                return Err(Failure::invalid(
                    "source",
                    "Pilih kejadian DP sumber yang sah.",
                ));
            }
        }
        Input::Payment(v) => {
            if p.kind == Kind::SinglePayment && v.allocations.len() != 1 {
                return Err(Failure::invalid("input.allocations", "Koreksi tetap pada satu tagihan asal."));
            }
            source_id(&v.supplier_id, owned, "input.supplier_id")?;
            if v.allocations.is_empty() || v.allocations.len() > MAX_ALLOCATIONS {
                return Err(Failure::invalid(
                    "input.allocations",
                    "Pilih satu sampai 100 tagihan.",
                ));
            }
            let mut seen = BTreeSet::new();
            let mut sum = 0_u64;
            for (index, line) in v.allocations.iter().enumerate() {
                source_id(
                    &line.source.document_id,
                    owned,
                    &format!("input.allocations.{index}.source.document_id"),
                )?;
                source_id(
                    &line.source.version_id,
                    owned,
                    &format!("input.allocations.{index}.source.version_id"),
                )?;
                if line.source.revision == 0
                    || line.source.revision > 1_000_000
                    || !seen.insert(&line.source.document_id)
                {
                    return Err(Failure::invalid(
                        format!("input.allocations.{index}.source"),
                        "Tagihan tidak boleh berulang dan harus memakai versi yang sah.",
                    ));
                }
                let n = amount(
                    &line.amount_minor,
                    &format!("input.allocations.{index}.amount_minor"),
                )?;
                sum = sum
                    .checked_add(n)
                    .filter(|n| *n <= MAX_AMOUNT_MINOR)
                    .ok_or_else(|| {
                        Failure::invalid(
                            "input.amount_minor",
                            "Total pembayaran melampaui batas jurnal.",
                        )
                    })?;
            }
            if sum != total {
                return Err(Failure::invalid(
                    "input.amount_minor",
                    "Jumlah pembayaran harus sama dengan total alokasi tagihan.",
                ));
            }
        }
    }
    Ok(Validated(p))
}

#[cfg(test)]
mod tests {
    use super::*;
    fn id(n: u32) -> Id {
        Id::parse(&format!("{n:08x}-1111-4111-8111-111111111111"), "id").unwrap()
    }
    fn actor() -> Actor {
        Actor {
            id: id(1),
            company: id(2),
            company_admin: true,
        }
    }
    fn today() -> Day {
        Day::parse("2026-12-10", "today").unwrap()
    }
    fn query(kind: ReadKind) -> ReadQuery {
        ReadQuery {
            company: id(2),
            kind,
            id: None,
            supplier: None,
            document_kind: None,
            q: String::new(),
            page: 1,
            per_page: 20,
        }
    }
    #[test]
    fn read_filters_cannot_cross_tenant_or_disguise_an_id_lookup() {
        let mut q = query(ReadKind::Documents);
        q.company = id(99);
        assert_eq!(validate_read(&actor(), q).unwrap_err().code, "forbidden");
        let mut q = query(ReadKind::Detail);
        assert!(validate_read(&actor(), q.clone()).is_err());
        q.id = Some(id(9));
        assert!(validate_read(&actor(), q.clone()).is_ok());
        q.q = "other".into();
        assert!(validate_read(&actor(), q).is_err());
        let mut q = query(ReadKind::Request);
        q.id = Some(id(3));
        q.page = 2;
        assert!(validate_read(&actor(), q).is_err());
        for kind in [
            ReadKind::Detail,
            ReadKind::History,
            ReadKind::Request,
            ReadKind::Suppliers,
            ReadKind::Accounts,
        ] {
            let mut q = query(kind);
            q.supplier = Some(id(8));
            assert!(validate_read(&actor(), q).is_err());
        }
    }
    #[test]
    fn invoice_picker_requires_one_supplier_and_server_paging_stays_bounded() {
        assert!(validate_read(&actor(), query(ReadKind::Invoices)).is_err());
        for per_page in [10, 20, 50, 100] {
            let mut q = query(ReadKind::Invoices);
            q.supplier = Some(id(8));
            q.per_page = per_page;
            assert!(validate_read(&actor(), q).is_ok());
        }
        for size in [0, 1, 21, 101, 10000] {
            let mut q = query(ReadKind::Documents);
            q.per_page = size;
            assert!(validate_read(&actor(), q).is_err());
        }
        for page in [0, 100001] {
            let mut q = query(ReadKind::Documents);
            q.page = page;
            assert!(validate_read(&actor(), q).is_err());
        }
        let mut q = query(ReadKind::Advances);
        q.document_kind = Some(Kind::BatchPayment);
        assert!(validate_read(&actor(), q).is_err());
    }
    // A repository that only records calls proves rejected inputs never reach
    // persistence; no fake journal or balance calculation masquerades as QA.
    struct Probe(std::sync::Arc<std::sync::atomic::AtomicUsize>);
    impl SupplierMoneyRepository for Probe {
        fn preview<'a>(
            &'a self,
            _: &'a Actor,
            _: &'a Validated,
        ) -> crate::business::ports::Operation<'a, Preview> {
            self.0.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
            Box::pin(async {
                Err(Failure {
                    code: "probe",
                    field: String::new(),
                    message: "probe",
                })
            })
        }
        fn apply<'a>(
            &'a self,
            _: &'a Actor,
            _: &'a Validated,
        ) -> crate::business::ports::Operation<'a, Applied> {
            self.0.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
            Box::pin(async {
                Err(Failure {
                    code: "probe",
                    field: String::new(),
                    message: "probe",
                })
            })
        }
        fn cancel<'a>(
            &'a self,
            _: &'a Actor,
            _: &'a Validated,
        ) -> crate::business::ports::Operation<'a, Outcome> {
            self.0.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
            Box::pin(async {
                Err(Failure {
                    code: "probe",
                    field: String::new(),
                    message: "probe",
                })
            })
        }
        fn read<'a>(
            &'a self,
            _: &'a Actor,
            _: &'a ValidatedRead,
        ) -> crate::business::ports::Operation<'a, ReadReply> {
            self.0.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
            Box::pin(async {
                Err(Failure {
                    code: "probe",
                    field: String::new(),
                    message: "probe",
                })
            })
        }
    }
    fn immediate<T>(future: impl std::future::Future<Output = T>) -> T {
        struct W;
        impl std::task::Wake for W {
            fn wake(self: std::sync::Arc<Self>) {}
        }
        let waker = std::task::Waker::from(std::sync::Arc::new(W));
        let mut cx = std::task::Context::from_waker(&waker);
        let mut f = std::pin::pin!(future);
        match f.as_mut().poll(&mut cx) {
            std::task::Poll::Ready(v) => v,
            std::task::Poll::Pending => panic!("probe must complete without I/O"),
        }
    }
    #[test]
    fn rejected_commands_and_ack_reads_never_reach_persistence() {
        use std::sync::{
            Arc,
            atomic::{AtomicUsize, Ordering},
        };
        let count = Arc::new(AtomicUsize::new(0));
        let case = SupplierMoney::new(Probe(count.clone()));
        let mut a = actor();
        a.company = id(99);
        assert_eq!(
            immediate(case.preview(&a, refund(), today()))
                .unwrap_err()
                .code,
            "forbidden"
        );
        assert!(immediate(case.apply(&actor(), refund(), today())).is_err());
        assert!(immediate(case.cancel(&actor(), refund(), today())).is_err());
        assert!(immediate(case.read(&actor(), query(ReadKind::Request))).is_err());
        assert_eq!(count.load(Ordering::SeqCst), 0);
        assert_eq!(
            immediate(case.preview(&actor(), refund(), today()))
                .unwrap_err()
                .code,
            "probe"
        );
        let mut p = refund();
        p.fingerprint = Some("a".repeat(64));
        assert_eq!(
            immediate(case.apply(&actor(), p.clone(), today()))
                .unwrap_err()
                .code,
            "probe"
        );
        assert_eq!(
            immediate(case.cancel(&actor(), p, today()))
                .unwrap_err()
                .code,
            "probe"
        );
        let mut q = query(ReadKind::Request);
        q.id = Some(id(3));
        assert_eq!(immediate(case.read(&actor(), q)).unwrap_err().code, "probe");
        assert_eq!(count.load(Ordering::SeqCst), 4);
    }
    fn refund() -> Command {
        Command {
            company_id: id(2),
            request_id: id(3),
            event_id: id(4),
            document_id: id(5),
            revision: 0,
            kind: Kind::AdvanceRefund,
            action: Action::Create,
            reason: String::new(),
            fingerprint: None,
            input: Some(Input::Refund(RefundInput {
                source: AdvanceSource {
                    scope: AdvanceScope::AssetPurchase,
                    owner_document_id: id(10),
                    advance_event_id: id(11),
                },
                date: "2026-12-10".into(),
                amount_minor: "400000000".into(),
                cash_account: "1110".into(),
                reference: "Pengembalian sisa DP".into(),
            })),
        }
    }
    fn payment() -> Command {
        let mut p = refund();
        p.kind = Kind::BatchPayment;
        p.input = Some(Input::Payment(PaymentInput {
            supplier_id: id(20),
            date: "2026-12-10".into(),
            amount_minor: "7500000000".into(),
            cash_account: "1110".into(),
            reference: "Pembayaran tiga tagihan".into(),
            allocations: [
                (30, InvoiceScope::ReceiptInvoice, "2000000000"),
                (40, InvoiceScope::AssetPurchase, "3000000000"),
                (50, InvoiceScope::DirectGoods, "2500000000"),
            ]
            .into_iter()
            .map(|(n, scope, amount)| PaymentAllocation {
                source: InvoiceSource {
                    scope,
                    document_id: id(n),
                    version_id: id(n + 1),
                    revision: 1,
                },
                amount_minor: amount.into(),
            })
            .collect(),
        }));
        p
    }
    #[test]
    fn refund_sources_share_a_boundary_without_changing_book_policy() {
        for scope in [
            AdvanceScope::GoodsOrder,
            AdvanceScope::AssetPurchase,
            AdvanceScope::LegacyAcquisition,
        ] {
            let mut p = refund();
            if let Some(Input::Refund(v)) = &mut p.input {
                v.source.scope = scope;
            }
            assert!(validate(&actor(), p, today(), false).is_ok())
        }
    }
    #[test]
    fn mixed_invoice_batch_has_one_exact_total() {
        let v = validate(&actor(), payment(), today(), false).unwrap();
        assert_eq!(v.command().kind, Kind::BatchPayment)
    }
    #[test]
    fn tenant_and_manual_role_are_never_inferred_from_sources() {
        let mut a = actor();
        a.company_admin = false;
        assert_eq!(
            validate(&a, refund(), today(), false).unwrap_err().code,
            "forbidden"
        );
        a = actor();
        a.company = id(99);
        assert_eq!(
            validate(&a, payment(), today(), false).unwrap_err().code,
            "forbidden"
        )
    }
    #[test]
    fn all_owned_identities_must_differ_from_each_other_and_sources() {
        let mut p = payment();
        p.event_id = p.request_id.clone();
        assert!(validate(&actor(), p, today(), false).is_err());
        let mut p = refund();
        if let Some(Input::Refund(v)) = &mut p.input {
            v.source.advance_event_id = id(5);
        }
        assert!(validate(&actor(), p, today(), false).is_err())
    }
    #[test]
    fn repeated_invoice_cannot_hide_behind_another_scope() {
        let mut p = payment();
        if let Some(Input::Payment(v)) = &mut p.input {
            v.allocations[1].source.document_id = v.allocations[0].source.document_id.clone();
        }
        assert!(validate(&actor(), p, today(), false).is_err())
    }
    #[test]
    fn batch_amount_must_equal_sum_and_each_line_is_positive() {
        let mut p = payment();
        if let Some(Input::Payment(v)) = &mut p.input {
            v.amount_minor = "7500000001".into();
        }
        assert!(validate(&actor(), p, today(), false).is_err());
        let mut p = payment();
        if let Some(Input::Payment(v)) = &mut p.input {
            v.allocations[0].amount_minor = "0".into();
        }
        assert!(validate(&actor(), p, today(), false).is_err())
    }
    #[test]
    fn integer_money_and_sum_are_bounded_without_float() {
        let mut p = payment();
        if let Some(Input::Payment(v)) = &mut p.input {
            v.allocations[0].amount_minor = "100000000000000".into();
        }
        assert!(validate(&actor(), p, today(), false).is_err());
        let mut p = refund();
        if let Some(Input::Refund(v)) = &mut p.input {
            v.amount_minor = "4.5".into();
        }
        assert!(validate(&actor(), p, today(), false).is_err())
    }
    #[test]
    fn source_revision_and_count_are_explicit_bounds() {
        let mut p = payment();
        if let Some(Input::Payment(v)) = &mut p.input {
            v.allocations[0].source.revision = 0;
        }
        assert!(validate(&actor(), p, today(), false).is_err());
        let mut p = payment();
        if let Some(Input::Payment(v)) = &mut p.input {
            v.allocations.clear();
        }
        assert!(validate(&actor(), p, today(), false).is_err())
    }
    #[test]
    fn today_wib_is_accepted_and_tomorrow_is_rejected() {
        assert!(validate(&actor(), refund(), today(), false).is_ok());
        let mut p = refund();
        if let Some(Input::Refund(v)) = &mut p.input {
            v.date = "2026-12-11".into();
        }
        assert!(validate(&actor(), p, today(), false).is_err())
    }
    #[test]
    fn kind_and_input_must_agree() {
        let mut p = payment();
        p.kind = Kind::AdvanceRefund;
        assert!(validate(&actor(), p, today(), false).is_err())
    }
    #[test]
    fn posting_requires_preview_and_corrections_require_reason() {
        assert!(validate(&actor(), refund(), today(), true).is_err());
        let mut p = refund();
        p.fingerprint = Some("a".repeat(64));
        assert!(validate(&actor(), p.clone(), today(), true).is_ok());
        p.action = Action::Update;
        p.revision = 1;
        assert!(validate(&actor(), p, today(), true).is_err())
    }
    #[test]
    fn delete_has_no_new_financial_fields() {
        let mut p = payment();
        p.action = Action::Delete;
        p.revision = 1;
        p.reason = "Koreksi salah catat".into();
        p.fingerprint = Some("b".repeat(64));
        assert!(validate(&actor(), p.clone(), today(), true).is_err());
        p.input = None;
        assert!(validate(&actor(), p, today(), true).is_ok())
    }
    #[test]
    fn more_than_100_invoices_is_rejected_before_any_repository_call() {
        let mut p = payment();
        if let Some(Input::Payment(v)) = &mut p.input {
            v.allocations = (0..101)
                .map(|i| PaymentAllocation {
                    source: InvoiceSource {
                        scope: InvoiceScope::ReceiptInvoice,
                        document_id: id(1000 + i * 2),
                        version_id: id(1001 + i * 2),
                        revision: 1,
                    },
                    amount_minor: "1".into(),
                })
                .collect();
            v.amount_minor = "101".into();
        }
        assert!(validate(&actor(), p, today(), false).is_err())
    }
    #[cfg(feature = "channel")]
    #[test]
    fn refund_cannot_supply_a_credit_account_or_server_balance() {
        let mut raw = serde_json::to_value(refund()).unwrap();
        raw["input"]["advance_account"] = serde_json::json!("bank_diversion");
        assert!(serde_json::from_value::<Command>(raw).is_err());
        let mut raw = serde_json::to_value(payment()).unwrap();
        raw["input"]["allocations"][0]["source"]["remaining_minor"] = serde_json::json!("99999999");
        assert!(serde_json::from_value::<Command>(raw).is_err())
    }
    #[cfg(feature = "channel")]
    #[test]
    fn strict_wire_roundtrip_preserves_exact_source_and_money() {
        for p in [refund(), payment()] {
            let wire = serde_json::to_vec(&p).unwrap();
            let q: Command = serde_json::from_slice(&wire).unwrap();
            assert_eq!(serde_json::to_vec(&q).unwrap(), wire);
            assert!(validate(&actor(), q, today(), false).is_ok())
        }
    }

    #[test]
    fn exactly_100_rows_and_max_total_remain_valid() {
        let mut p = payment();
        if let Some(Input::Payment(v)) = &mut p.input {
            v.allocations = (0..100)
                .map(|i| PaymentAllocation {
                    source: InvoiceSource {
                        scope: InvoiceScope::ReceiptInvoice,
                        document_id: id(1000 + i * 2),
                        version_id: id(1001 + i * 2),
                        revision: 1,
                    },
                    amount_minor: "1000000000000".into(),
                })
                .collect();
            v.amount_minor = MAX_AMOUNT_MINOR.to_string();
        }
        assert!(validate(&actor(), p, today(), false).is_ok())
    }
    #[test]
    fn revision_fingerprint_and_money_errors_are_explicit() {
        for value in ["", "A", &"a".repeat(63), &"a".repeat(65), &"A".repeat(64)] {
            let mut p = refund();
            p.fingerprint = Some(value.into());
            assert!(validate(&actor(), p, today(), false).is_err())
        }
        for value in ["", "01", "1e3", "-1"] {
            let mut p = refund();
            if let Some(Input::Refund(v)) = &mut p.input {
                v.amount_minor = value.into();
            }
            assert!(validate(&actor(), p, today(), false).is_err())
        }
        let mut p = refund();
        p.action = Action::Update;
        p.reason = "Perbaiki nominal".into();
        p.revision = 1_000_000;
        assert!(validate(&actor(), p.clone(), today(), false).is_ok());
        p.revision += 1;
        assert!(validate(&actor(), p, today(), false).is_err())
    }
    #[test]
    fn invoice_source_error_identifies_the_affected_row() {
        let mut p = payment();
        if let Some(Input::Payment(v)) = &mut p.input {
            v.allocations[1].source.version_id = id(3);
        }
        assert_eq!(
            validate(&actor(), p, today(), false).unwrap_err().field,
            "input.allocations.1.source.version_id"
        )
    }
    #[cfg(feature = "channel")]
    #[test]
    fn duplicate_and_unknown_wire_fields_are_not_silently_replaced() {
        let wire = serde_json::to_string(&refund()).unwrap();
        let duplicate = wire.replace(
            "\"cash_account\":\"1110\"",
            "\"cash_account\":\"1110\",\"cash_account\":\"1120\"",
        );
        assert_ne!(duplicate, wire);
        assert!(serde_json::from_str::<Command>(&duplicate).is_err());
        let mut raw = serde_json::to_value(payment()).unwrap();
        raw["made_by"] = serde_json::json!("someone_else");
        assert!(serde_json::from_value::<Command>(raw).is_err());
        let mut raw = serde_json::to_value(payment()).unwrap();
        raw["input"]["allocations"][0]["balance_minor"] = serde_json::json!("99999");
        assert!(serde_json::from_value::<Command>(raw).is_err())
    }
    fn single() -> Command {
        let mut p = payment(); p.kind = Kind::SinglePayment;
        p.action = Action::Update; p.revision = 1; p.reason = "Nominal salah".into();
        if let Some(Input::Payment(v)) = &mut p.input {
            v.allocations.truncate(1); v.amount_minor = v.allocations[0].amount_minor.clone();
        }
        p
    }
    #[test]
    fn single_payment_is_correction_only_and_keeps_one_invoice() {
        let p = single(); assert!(validate(&actor(), p.clone(), today(), false).is_ok());
        let mut create = p.clone(); create.action = Action::Create; create.revision = 0;
        assert_eq!(validate(&actor(), create, today(), false).unwrap_err().field, "action");
        let mut multiple = p.clone();
        if let Some(Input::Payment(v)) = &mut multiple.input {
            let mut second = v.allocations[0].clone(); second.source.document_id = id(90);
            second.source.version_id = id(91); v.allocations.push(second);
        }
        assert_eq!(validate(&actor(), multiple, today(), false).unwrap_err().field, "input.allocations");
    }
    #[test]
    fn single_empty_legacy_reference_is_valid_but_type_tenant_and_nonce_are_strict() {
        let mut p = single(); if let Some(Input::Payment(v)) = &mut p.input { v.reference.clear(); }
        assert!(validate(&actor(), p.clone(), today(), false).is_ok());
        let mut other_company = p.clone(); other_company.company_id = id(99);
        assert_eq!(validate(&actor(), other_company, today(), false).unwrap_err().code,"forbidden");
        let mut wrong = refund(); wrong.kind = Kind::SinglePayment; wrong.action=Action::Update; wrong.revision=1; wrong.reason="Salah".into();
        assert_eq!(validate(&actor(), wrong, today(), false).unwrap_err().field,"input");
        let mut nonce = p.clone(); nonce.request_id = nonce.document_id.clone();
        assert_eq!(validate(&actor(), nonce, today(), false).unwrap_err().field,"request_id");
        assert_eq!(validate(&actor(), p.clone(), today(), true).unwrap_err().field,"fingerprint");
        p.fingerprint=Some("a".repeat(64)); assert!(validate(&actor(),p,today(),true).is_ok());
    }
    #[test]
    fn single_delete_never_accepts_new_payment_fields() {
        let mut p=single();p.action=Action::Delete;
        assert_eq!(validate(&actor(),p.clone(),today(),false).unwrap_err().field,"input");
        p.input=None;assert!(validate(&actor(),p,today(),false).is_ok());
    }

}
