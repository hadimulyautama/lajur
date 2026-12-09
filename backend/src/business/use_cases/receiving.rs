use crate::business::models::reads::{ReadKind, ReadQuery, ReadReply};
use crate::business::{
    models::{Action, Actor, Applied, Command, Failure, Preview, ValidatedCommand},
    ports::ReceivingRepository,
    services::input::{Day, minor, quantity, text},
};
use std::collections::BTreeSet;

pub struct Receiving<R> {
    repository: R,
}
impl<R: ReceivingRepository> Receiving<R> {
    pub fn new(repository: R) -> Self {
        Self { repository }
    }
    pub async fn read(&self, actor: &Actor, query: ReadQuery) -> Result<ReadReply, Failure> {
        if !actor.company_admin || actor.company != query.company {
            return Err(Failure::forbidden());
        }
        text(&query.q, 160, false, "q")?;
        if query.page == 0 || query.page > 10000 || ![10, 20, 50, 100].contains(&query.per_page) {
            return Err(Failure::invalid(
                "page",
                "Pilih halaman dan jumlah 10, 20, 50 atau 100.",
            ));
        }
        if matches!(
            query.kind,
            ReadKind::Order | ReadKind::Receipt | ReadKind::History | ReadKind::Request
        ) && query.id.is_none()
        {
            return Err(Failure::invalid("id", "Pilih dokumen yang sah."));
        }
        if query.kind == ReadKind::Choices {
            if !matches!(
                query.choice_kind.as_deref(),
                Some("warehouse" | "grni_account")
            ) {
                return Err(Failure::invalid("kind", "Jenis pilihan tidak tersedia."));
            }
            if let Some(selected) = &query.selected {
                text(selected, 64, false, "selected")?;
            }
        }
        self.repository.read(actor, &query).await
    }
    pub async fn preview(
        &self,
        actor: &Actor,
        command: Command,
        today: Day,
    ) -> Result<Preview, Failure> {
        let validated = validate(actor, command, today, false)?;
        self.repository.preview(actor, &validated).await
    }
    pub async fn apply(
        &self,
        actor: &Actor,
        command: Command,
        today: Day,
    ) -> Result<Applied, Failure> {
        let validated = validate(actor, command, today, true)?;
        self.repository.apply(actor, &validated).await
    }
}

fn validate(
    actor: &Actor,
    command: Command,
    today: Day,
    writing: bool,
) -> Result<ValidatedCommand, Failure> {
    if !actor.company_admin || actor.company != command.company {
        return Err(Failure::forbidden());
    }
    let identities = [
        &command.request,
        &command.event,
        &command.receipt,
        &command.order,
    ];
    if identities.iter().collect::<BTreeSet<_>>().len() != identities.len() {
        return Err(Failure::invalid(
            "request_id",
            "Identitas permintaan dan dokumen harus berbeda.",
        ));
    }
    if command.order_revision == 0
        || command.order_revision > 2_147_483_646
        || command.revision > 1_000_000
        || ((command.action == Action::Receive) != (command.revision == 0))
    {
        return Err(Failure::invalid(
            "revision",
            "Revisi atau tindakan tidak sesuai.",
        ));
    }
    let valid_fingerprint = command.fingerprint.as_ref().is_some_and(|v| {
        v.len() == 64
            && v.bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    });
    if writing && !valid_fingerprint || command.fingerprint.is_some() && !valid_fingerprint {
        return Err(Failure::invalid(
            "fingerprint",
            "Pratinjau perlu diperbarui sebelum Simpan.",
        ));
    }
    text(
        &command.reason,
        240,
        command.action != Action::Receive,
        "reason",
    )?;
    if command.action == Action::Delete {
        if command.input.is_some() {
            return Err(Failure::invalid(
                "input",
                "Hapus memakai dokumen tersimpan, bukan isian pengganti.",
            ));
        }
        return Ok(ValidatedCommand(command));
    }
    let input = command
        .input
        .as_ref()
        .ok_or_else(|| Failure::invalid("input", "Rincian penerimaan belum lengkap."))?;
    let received = Day::parse(&input.received_on, "input.received_on")?;
    if received > today {
        return Err(Failure::invalid(
            "input.received_on",
            "Tanggal penerimaan tidak boleh di masa depan.",
        ));
    }
    text(&input.delivery_number, 120, false, "input.delivery_number")?;
    text(&input.reference, 240, false, "input.reference")?;
    if input.items.is_empty() || input.items.len() > 40 {
        return Err(Failure::invalid(
            "input.items",
            "Isi 1 sampai 40 baris penerimaan.",
        ));
    }
    let mut items = BTreeSet::new();
    for (index, item) in input.items.iter().enumerate() {
        if !items.insert(&item.order_item) {
            return Err(Failure::invalid(
                format!("input.items.{index}.order_item_id"),
                "Baris Pesanan tidak boleh berulang.",
            ));
        }
        if quantity(&item.quantity, &format!("input.items.{index}.quantity"))? == 0 {
            return Err(Failure::invalid(
                format!("input.items.{index}.quantity"),
                "Jumlah penerimaan harus lebih dari nol.",
            ));
        }
    }
    if let Some(recognition) = &input.recognition {
        let control = Day::parse(&recognition.control_on, "input.recognition.control_on")?;
        if control < received || control > today {
            return Err(Failure::invalid(
                "input.recognition.control_on",
                "Periksa tanggal penguasaan; tanggal tidak digeser otomatis.",
            ));
        }
        text(
            &recognition.grni_account,
            64,
            true,
            "input.recognition.grni_account",
        )?;
        text(
            &recognition.evidence,
            240,
            true,
            "input.recognition.evidence",
        )?;
        let mut costs = BTreeSet::new();
        for (index, cost) in recognition.costs.iter().enumerate() {
            if !costs.insert(&cost.order_item) || !items.contains(&cost.order_item) {
                return Err(Failure::invalid(
                    format!("input.recognition.costs.{index}.order_item_id"),
                    "Dasar biaya harus tepat pada baris penerimaan.",
                ));
            }
            if minor(
                &cost.unit_cost_minor,
                &format!("input.recognition.costs.{index}.unit_cost_minor"),
            )? == 0
            {
                return Err(Failure::invalid(
                    format!("input.recognition.costs.{index}.unit_cost_minor"),
                    "Isi biaya sementara yang terverifikasi; belum diketahui tidak diisi nol.",
                ));
            }
        }
        if costs != items {
            return Err(Failure::invalid(
                "input.recognition.costs",
                "Setiap barang yang diakui memerlukan dasar biaya terverifikasi.",
            ));
        }
    } else if command.action == Action::Recognize {
        return Err(Failure::invalid(
            "input.recognition",
            "Lengkapi penguasaan dan dasar biaya sebelum pengakuan.",
        ));
    }
    // Remaining order quantities, immutable unit snapshots, periods, basis
    // rounding and dependency/replay guards are revalidated in one canonical
    // persistence transaction, never inferred from browser input or a preview.
    Ok(ValidatedCommand(command))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::business::models::{Id, ReceiptInput, ReceiptItem, Recognition, VerifiedCost};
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
        Day::parse("2026-12-08", "today").unwrap()
    }
    fn command() -> Command {
        Command {
            company: id(2),
            request: id(3),
            event: id(4),
            receipt: id(5),
            order: id(6),
            revision: 0,
            order_revision: 2,
            action: Action::Receive,
            reason: String::new(),
            fingerprint: Some("a".repeat(64)),
            input: Some(ReceiptInput {
                warehouse: id(7),
                received_on: "2026-12-08".into(),
                delivery_number: "BAST-1".into(),
                reference: "".into(),
                items: vec![ReceiptItem {
                    order_item: id(8),
                    quantity: "60".into(),
                }],
                recognition: None,
            }),
        }
    }
    fn owned(c: &mut Command) {
        c.input.as_mut().unwrap().recognition = Some(Recognition {
            control_on: "2026-12-08".into(),
            grni_account: "2109".into(),
            evidence: "Bukti verifikasi contoh".into(),
            costs: vec![VerifiedCost {
                order_item: id(8),
                unit_cost_minor: "25000000".into(),
            }],
        });
    }
    #[test]
    fn physical_receipt_has_no_invented_zero_cost() {
        let c = command();
        let v = validate(&actor(), c, today(), true).unwrap();
        assert!(v.command().input.as_ref().unwrap().recognition.is_none());
    }
    #[test]
    fn one_save_can_receive_and_recognize_all_verified_items() {
        let mut c = command();
        owned(&mut c);
        assert!(validate(&actor(), c, today(), true).is_ok());
    }
    #[test]
    fn company_and_role_cannot_come_from_client_input() {
        let mut c = command();
        c.company = id(20);
        assert_eq!(
            validate(&actor(), c, today(), true).unwrap_err().code,
            "forbidden"
        );
        let mut a = actor();
        a.company_admin = false;
        assert_eq!(
            validate(&a, command(), today(), true).unwrap_err().code,
            "forbidden"
        );
    }
    #[test]
    fn source_rows_cannot_repeat_or_use_zero_quantity() {
        let mut c = command();
        let duplicate = c.input.as_ref().unwrap().items[0].clone();
        c.input.as_mut().unwrap().items.push(duplicate);
        assert!(validate(&actor(), c, today(), true).is_err());
        let mut c = command();
        c.input.as_mut().unwrap().items[0].quantity = "0".into();
        assert!(validate(&actor(), c, today(), true).is_err());
    }
    #[test]
    fn ownership_needs_verified_cost_and_matching_rows() {
        let mut c = command();
        owned(&mut c);
        c.input
            .as_mut()
            .unwrap()
            .recognition
            .as_mut()
            .unwrap()
            .costs
            .clear();
        assert_eq!(
            validate(&actor(), c, today(), true).unwrap_err().field,
            "input.recognition.costs"
        );
        let mut c = command();
        owned(&mut c);
        c.input
            .as_mut()
            .unwrap()
            .recognition
            .as_mut()
            .unwrap()
            .costs[0]
            .unit_cost_minor = "0".into();
        assert!(validate(&actor(), c, today(), true).is_err());
    }
    #[test]
    fn calendar_and_control_dates_are_not_shifted() {
        let mut c = command();
        c.input.as_mut().unwrap().received_on = "2026-12-09".into();
        assert!(validate(&actor(), c, today(), true).is_err());
        let mut c = command();
        owned(&mut c);
        c.input
            .as_mut()
            .unwrap()
            .recognition
            .as_mut()
            .unwrap()
            .control_on = "2026-12-07".into();
        assert!(validate(&actor(), c, today(), true).is_err());
    }
    #[test]
    fn recognize_and_delete_are_explicit_not_new_receipts() {
        let mut c = command();
        c.revision = 1;
        c.action = Action::Recognize;
        c.reason = "Verifikasi penguasaan".into();
        assert!(validate(&actor(), c, today(), true).is_err());
        let mut c = command();
        c.revision = 1;
        c.action = Action::Delete;
        c.reason = "Transaksi tidak ada".into();
        assert!(validate(&actor(), c.clone(), today(), true).is_err());
        c.input = None;
        assert!(validate(&actor(), c, today(), true).is_ok());
    }
    #[test]
    fn preview_can_run_without_claiming_a_save_fingerprint() {
        let mut c = command();
        c.fingerprint = None;
        assert!(validate(&actor(), c.clone(), today(), false).is_ok());
        assert_eq!(
            validate(&actor(), c, today(), true).unwrap_err().field,
            "fingerprint"
        );
    }
    #[cfg(feature = "channel")]
    #[test]
    fn command_codec_rejects_unknown_authority_fields_and_noncanonical_ids() {
        let c = command();
        let mut raw = serde_json::to_value(&c).unwrap();
        assert!(raw.get("company_id").is_some());
        assert!(raw.get("company").is_none());
        raw["actor_id"] = serde_json::json!(id(99).as_str());
        assert!(serde_json::from_value::<Command>(raw).is_err());
        let mut raw = serde_json::to_value(&c).unwrap();
        raw["company_id"] = serde_json::json!("00000000-0000-0000-0000-000000000000");
        assert!(serde_json::from_value::<Command>(raw).is_err());
    }
    #[cfg(feature = "channel")]
    #[test]
    fn codec_keeps_unknown_recognition_separate_from_a_proven_zero_preview() {
        let raw = serde_json::to_value(command()).unwrap();
        assert!(raw["input"]["recognition"].is_null());
        let zero = Preview {
            fingerprint: "a".repeat(64),
            items: vec![],
            total_minor: Some("0".into()),
            journal: vec![],
            message: "Nol terbukti dari alokasi".into(),
        };
        assert_eq!(serde_json::to_value(zero).unwrap()["total_minor"], "0");
    }

    #[test]
    fn request_id_and_versions_are_validated_before_repository() {
        let mut c = command();
        c.request = c.receipt.clone();
        assert!(validate(&actor(), c, today(), true).is_err());
        let mut c = command();
        c.revision = 1;
        assert!(validate(&actor(), c, today(), true).is_err());
        let mut c = command();
        c.order_revision = 0;
        assert!(validate(&actor(), c, today(), true).is_err());
    }
}
