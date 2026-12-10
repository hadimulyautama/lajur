use crate::business::{
    models::purchasing::{Applied, Preview},
    ports::purchasing::PurchasingRepository,
};
use crate::business::{
    models::{
        Actor, Failure,
        purchasing::{Action, Command, Input, Kind, KindSource, Validated},
    },
    services::input::{Day, minor, quantity, text},
};
use std::collections::BTreeSet;

pub struct Purchasing<R> {
    repository: R,
}
impl<R: PurchasingRepository> Purchasing<R> {
    pub fn new(repository: R) -> Self {
        Self { repository }
    }
    pub async fn read(
        &self,
        actor: &Actor,
        query: crate::business::models::purchasing_reads::ReadQuery,
    ) -> Result<crate::business::models::purchasing_reads::ReadReply, Failure>
    where
        R: crate::business::ports::purchasing::PurchasingReader,
    {
        let checked = crate::business::models::purchasing_reads::validate(actor, query)?;
        self.repository.read(actor, &checked).await
    }
    pub async fn preview(
        &self,
        actor: &Actor,
        command: Command,
        today: Day,
    ) -> Result<Preview, Failure> {
        let checked = validate(actor, command, today, false)?;
        self.repository.preview(actor, &checked).await
    }
    pub async fn apply(
        &self,
        actor: &Actor,
        command: Command,
        today: Day,
    ) -> Result<Applied, Failure> {
        let checked = validate(actor, command, today, true)?;
        self.repository.apply(actor, &checked).await
    }
}

/// Boundary validation only. Remaining quantities, dates, account roles,
/// dependencies, stock valuation and journals must be revalidated by the one
/// repository transaction under the canonical source locks.
pub fn validate(
    actor: &Actor,
    command: Command,
    today: Day,
    writing: bool,
) -> Result<Validated, Failure> {
    crate::business::services::authority::require_company_admin(actor, &command.company_id)?;
    let identities = [
        &command.request_id,
        &command.event_id,
        &command.document_id,
        &command.source.document_id,
        &command.source.version_id,
    ];
    // A native purchase's first immutable row is also its document root.
    // Only that real source pair may coincide; command identities never may.
    let native_initial_source = command.source.kind == KindSource::DirectInvoice
        && command.source.revision == 1
        && command.source.document_id == command.source.version_id;
    let distinct = identities.iter().collect::<BTreeSet<_>>().len();
    let command_ids = &identities[..3];
    if distinct != identities.len() - usize::from(native_initial_source)
        || command_ids.iter().collect::<BTreeSet<_>>().len() != command_ids.len()
        || command_ids.iter().any(|id| **id == command.source.document_id || **id == command.source.version_id)
    {
        return Err(Failure::invalid(
            "request_id",
            "Identitas permintaan, peristiwa dan sumber harus berbeda.",
        ));
    }
    if command.source.revision == 0
        || command.source.revision > 1_000_000
        || command.revision > 1_000_000
        || ((command.action == Action::Create) != (command.revision == 0))
    {
        return Err(Failure::invalid(
            "revision",
            "Revisi atau tindakan tidak sesuai.",
        ));
    }
    let source_matches = match command.kind {
        Kind::Invoice => command.source.kind == KindSource::Receipt,
        Kind::Return => matches!(command.source.kind, KindSource::Invoice | KindSource::DirectInvoice | KindSource::AssetInvoice),
        Kind::Refund => command.source.kind == KindSource::Return,
    };
    if !source_matches {
        return Err(Failure::invalid(
            "source",
            "Jenis sumber tidak sesuai dengan transaksi.",
        ));
    }
    text(
        &command.reason,
        240,
        command.action != Action::Create,
        "reason",
    )?;
    crate::business::services::financial_envelope::validate_fingerprint(
        command.fingerprint.as_deref(), writing,
    ).map_err(|mut error| {
        error.message = "Perbarui ringkasan dampak sebelum Simpan.";
        error
    })?;
    if command.action == Action::Delete {
        if command.input.is_some() {
            return Err(Failure::invalid(
                "input",
                "Hapus memakai transaksi tersimpan, bukan isian pengganti.",
            ));
        }
        return Ok(Validated(command));
    }
    let input = command
        .input
        .as_ref()
        .ok_or_else(|| Failure::invalid("input", "Rincian transaksi belum lengkap."))?;
    if input.kind() != command.kind {
        return Err(Failure::invalid(
            "input.kind",
            "Jenis isian tidak sesuai transaksi.",
        ));
    }
    let (date, reference, account, items) = match input {
        Input::Invoice {
            invoice_on,
            due_on,
            vendor_number,
            payable_account,
            reference,
            items,
        } => {
            let day = Day::parse(invoice_on, "input.invoice_on")?;
            if let Some(due) = due_on {
                if Day::parse(due, "input.due_on")? < day {
                    return Err(Failure::invalid(
                        "input.due_on",
                        "Jatuh tempo tidak boleh sebelum tanggal faktur.",
                    ));
                }
            }
            text(vendor_number, 120, true, "input.vendor_number")?;
            (day, reference, payable_account, Some(items))
        }
        Input::Return {
            returned_on,
            vendor_credit_account,
            gain_account,
            credit_confirmed,
            reference,
            items,
        } => {
            if command.source.kind == KindSource::AssetInvoice {
                if credit_confirmed.as_deref() != Some("sesuai_nilai_unit") || gain_account.is_none() {
                    return Err(Failure::invalid("input.credit_confirmed", "Cocokkan kredit pemasok dengan nilai unit sumber."));
                }
                text(gain_account.as_deref().unwrap_or(""),64,false,"input.gain_account")?;
                text(reference,240,true,"input.reference")?;
                if items.iter().any(|item| item.quantity != "1") {
                    return Err(Failure::invalid("input.items", "Pilih identitas unit utuh, jumlah harus 1."));
                }
            } else if gain_account.is_some() || credit_confirmed.is_some() {
                return Err(Failure::invalid("input", "Rincian pelepasan aset hanya tersedia untuk sumber aset."));
            }
            (Day::parse(returned_on, "input.returned_on")?, reference, vendor_credit_account, Some(items))
        },
        Input::Refund {
            refunded_on,
            cash_account,
            amount_minor,
            reference,
        } => {
            let amount = minor(amount_minor, "input.amount_minor")?;
            if amount == 0 || amount > 100_000_000_000_000 {
                return Err(Failure::invalid(
                    "input.amount_minor",
                    "Isi jumlah refund positif dalam batas transaksi.",
                ));
            }
            (
                Day::parse(refunded_on, "input.refunded_on")?,
                reference,
                cash_account,
                None,
            )
        }
    };
    if date > today {
        return Err(Failure::invalid(
            "input.date",
            "Tanggal transaksi tidak boleh di masa depan.",
        ));
    }
    text(reference, 240, false, "input.reference")?;
    text(account, 64, true, "input.account")?;
    if let Some(items) = items {
        if items.is_empty() || items.len() > 40 {
            return Err(Failure::invalid(
                "input.items",
                "Isi 1 sampai 40 baris transaksi.",
            ));
        }
        let mut unique = BTreeSet::new();
        for (index, item) in items.iter().enumerate() {
            if !unique.insert(&item.order_item_id) {
                return Err(Failure::invalid(
                    format!("input.items.{index}.order_item_id"),
                    "Baris sumber tidak boleh berulang.",
                ));
            }
            if quantity(&item.quantity, &format!("input.items.{index}.quantity"))? == 0 {
                return Err(Failure::invalid(
                    format!("input.items.{index}.quantity"),
                    "Jumlah harus lebih dari nol.",
                ));
            }
        }
    }
    Ok(Validated(command))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::business::models::{
        Id,
        purchasing::{Item, Source},
    };
    fn id(n: u8) -> Id {
        Id::parse(&format!("00000000-0000-4000-8000-{n:012}"), "id").unwrap()
    }
    fn actor() -> Actor {
        Actor {
            id: id(1),
            company: id(2),
            company_admin: true,
        }
    }
    fn today() -> Day {
        Day::parse("2027-01-13", "today").unwrap()
    }
    fn invoice() -> Command {
        Command {
            company_id: id(2),
            request_id: id(3),
            event_id: id(4),
            document_id: id(5),
            revision: 0,
            kind: Kind::Invoice,
            action: Action::Create,
            source: Source {
                kind: KindSource::Receipt,
                document_id: id(6),
                version_id: id(7),
                revision: 1,
            },
            reason: String::new(),
            fingerprint: Some("a".repeat(64)),
            input: Some(Input::Invoice {
                invoice_on: "2027-01-05".into(),
                due_on: None,
                vendor_number: "INV-1".into(),
                payable_account: "2101".into(),
                reference: String::new(),
                items: vec![Item {
                    order_item_id: id(8),
                    quantity: "40".into(),
                }],
            }),
        }
    }
    #[test]
    fn invoice_carries_its_date_and_source_without_client_stock_or_price() {
        assert!(validate(&actor(), invoice(), today(), true).is_ok());
    }
    #[test]
    fn tenant_role_ids_and_versions_are_checked_before_repository() {
        let mut c = invoice();
        c.company_id = id(20);
        assert_eq!(
            validate(&actor(), c, today(), true).unwrap_err().code,
            "forbidden"
        );
        let mut a = actor();
        a.company_admin = false;
        assert!(validate(&a, invoice(), today(), true).is_err());
        let mut c = invoice();
        c.request_id = c.source.document_id.clone();
        assert!(validate(&actor(), c, today(), true).is_err());
        let mut c = invoice();
        c.source.revision = 0;
        assert!(validate(&actor(), c, today(), true).is_err());
    }
    #[test]
    fn source_kinds_cannot_turn_a_receipt_into_an_invoice_or_refund() {
        let mut c = invoice();
        c.source.kind = KindSource::Invoice;
        assert!(validate(&actor(), c, today(), true).is_err());
    }
    fn direct_return() -> Command {
        let mut command = invoice();
        command.kind = Kind::Return;
        command.source.kind = KindSource::DirectInvoice;
        command.source.version_id = command.source.document_id.clone();
        command.input = Some(Input::Return {
            returned_on: "2027-01-05".into(),
            vendor_credit_account: "1190".into(),
            gain_account: None,
            credit_confirmed: None,
            reference: "Pengembalian barang dari faktur asal".into(),
            items: vec![Item { order_item_id: id(8), quantity: "3".into() }],
        });
        command
    }
    #[test]
    fn asset_return_requires_real_distinct_source_unit_and_credit_confirmation() {
        let mut command = direct_return();
        command.source.kind = KindSource::AssetInvoice;
        command.source.version_id = id(9);
        command.input = Some(Input::Return { returned_on: "2027-01-05".into(), vendor_credit_account: "1190".into(), gain_account: Some(String::new()), credit_confirmed: Some("sesuai_nilai_unit".into()), reference: "Bukti kredit unit".into(), items: vec![Item { order_item_id: id(8), quantity: "1".into() }] });
        assert!(validate(&actor(), command.clone(), today(), true).is_ok());
        let mut wrong = command.clone(); wrong.source.version_id = wrong.source.document_id.clone();
        assert!(validate(&actor(), wrong, today(), true).is_err());
        if let Some(Input::Return {credit_confirmed,..}) = &mut command.input { *credit_confirmed = None; }
        assert!(validate(&actor(), command, today(), true).is_err());
    }
    #[test]
    fn native_return_accepts_the_real_initial_root_and_version() {
        assert!(validate(&actor(), direct_return(), today(), true).is_ok());
        let mut command = direct_return();
        command.source.version_id = id(9);
        command.source.revision = 2;
        assert!(validate(&actor(), command, today(), true).is_ok());
    }
    #[test]
    fn native_source_identity_exception_never_covers_command_ids_or_later_versions() {
        for which in 0..3 {
            let mut command = direct_return();
            match which {
                0 => command.request_id = command.source.document_id.clone(),
                1 => command.event_id = command.source.version_id.clone(),
                _ => command.document_id = command.source.document_id.clone(),
            }
            assert!(validate(&actor(), command, today(), true).is_err());
        }
        let mut command = direct_return();
        command.source.revision = 2;
        assert!(validate(&actor(), command, today(), true).is_err());
        let mut command = invoice();
        command.source.version_id = command.source.document_id.clone();
        assert!(validate(&actor(), command, today(), true).is_err());
    }
    #[test]
    fn a_native_invoice_is_only_a_return_source_never_a_receipt_or_refund() {
        let mut command = invoice();
        command.source.kind = KindSource::DirectInvoice;
        assert!(validate(&actor(), command, today(), true).is_err());
        let mut command = direct_return();
        command.kind = Kind::Refund;
        command.input = Some(Input::Refund { refunded_on: "2027-01-05".into(), cash_account: "1110".into(), amount_minor: "100".into(), reference: String::new() });
        assert!(validate(&actor(), command, today(), true).is_err());
    }
    #[test]
    fn corrections_require_reason_and_a_current_revision() {
        let mut c = invoice();
        c.action = Action::Update;
        assert!(validate(&actor(), c.clone(), today(), true).is_err());
        c.revision = 1;
        assert!(validate(&actor(), c.clone(), today(), true).is_err());
        c.reason = "Salah referensi".into();
        assert!(validate(&actor(), c, today(), true).is_ok());
    }
    #[test]
    fn delete_has_no_replacement_input() {
        let mut c = invoice();
        c.action = Action::Delete;
        c.revision = 1;
        c.reason = "Transaksi tidak ada".into();
        assert!(validate(&actor(), c.clone(), today(), true).is_err());
        c.input = None;
        assert!(validate(&actor(), c, today(), true).is_ok());
    }
    #[test]
    fn preview_may_omit_fingerprint_but_save_cannot() {
        let mut c = invoice();
        c.fingerprint = None;
        assert!(validate(&actor(), c.clone(), today(), false).is_ok());
        assert!(validate(&actor(), c, today(), true).is_err());
    }
    #[test]
    fn repeated_rows_and_nonpositive_quantities_are_rejected() {
        let mut c = invoice();
        if let Some(Input::Invoice { items, .. }) = &mut c.input {
            items.push(items[0].clone());
        }
        assert!(validate(&actor(), c, today(), true).is_err());
        for q in ["0", "-1", "1e3", "1.0000001"] {
            let mut c = invoice();
            if let Some(Input::Invoice { items, .. }) = &mut c.input {
                items[0].quantity = q.into();
            }
            assert!(validate(&actor(), c, today(), true).is_err());
        }
    }
    #[test]
    fn invoice_due_date_and_calendar_are_not_silently_shifted() {
        for date in ["2027-01-04", "2027-02-30"] {
            let mut c = invoice();
            if let Some(Input::Invoice { due_on, .. }) = &mut c.input {
                *due_on = Some(date.into());
            }
            assert!(validate(&actor(), c, today(), true).is_err());
        }
    }
    #[test]
    fn return_and_refund_are_separate_intents() {
        let mut c = invoice();
        c.kind = Kind::Return;
        c.source.kind = KindSource::Invoice;
        c.input = Some(Input::Return {
            returned_on: "2027-01-12".into(),
            vendor_credit_account: "1190".into(),
            gain_account: None,
            credit_confirmed: None,
            reference: String::new(),
            items: vec![Item {
                order_item_id: id(8),
                quantity: "10".into(),
            }],
        });
        assert!(validate(&actor(), c, today(), true).is_ok());
        let mut c = invoice();
        c.kind = Kind::Refund;
        c.source.kind = KindSource::Return;
        c.input = Some(Input::Refund {
            refunded_on: "2027-01-13".into(),
            cash_account: "1101".into(),
            amount_minor: "100000000".into(),
            reference: String::new(),
        });
        assert!(validate(&actor(), c.clone(), today(), true).is_ok());
        if let Some(Input::Refund { amount_minor, .. }) = &mut c.input {
            *amount_minor = "0".into();
        }
        assert!(validate(&actor(), c, today(), true).is_err());
    }
    #[cfg(feature = "channel")]
    #[test]
    fn codec_rejects_authority_price_and_tax_injections() {
        let raw = serde_json::to_value(invoice()).unwrap();
        for field in ["actor_id", "journal", "balance", "principal"] {
            let mut v = raw.clone();
            v[field] = serde_json::json!("injected");
            assert!(serde_json::from_value::<Command>(v).is_err());
        }
        for field in ["price_minor", "ppn", "warehouse_id", "supplier_id"] {
            let mut v = raw.clone();
            v["input"][field] = serde_json::json!("injected");
            assert!(serde_json::from_value::<Command>(v).is_err());
        }
        let mut v = raw;
        v["input"]["items"][0]["value_minor"] = serde_json::json!("1");
        assert!(serde_json::from_value::<Command>(v).is_err());
    }
}
