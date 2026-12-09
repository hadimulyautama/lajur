//! Closed read intents. No client-supplied tenant/actor, arbitrary RPC name,
//! SQL filter or pagination outside the agreed 10/20/50/100 contract.
use super::{Actor, Failure, Id, purchasing::Kind};
use crate::business::services::input::text;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ReadKind {
    Sources,
    Source,
    Choices,
    Documents,
    Document,
    History,
    Request,
}
impl ReadKind {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Sources => "sources",
            Self::Source => "source",
            Self::Choices => "choices",
            Self::Documents => "documents",
            Self::Document => "document",
            Self::History => "history",
            Self::Request => "request",
        }
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AccountKind {
    Payable,
    VendorCredit,
    Cash,
}
impl AccountKind {
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Payable => "payable_account",
            Self::VendorCredit => "vendor_credit_account",
            Self::Cash => "cash_account",
        }
    }
}
#[derive(Clone, Debug)]
pub struct ReadQuery {
    pub company: Id,
    pub kind: ReadKind,
    pub id: Option<Id>,
    /// Target operation: invoice selects receipts; return selects invoices;
    /// refund selects returns. Never infer a source type from a document number.
    pub document_kind: Option<Kind>,
    pub account_kind: Option<AccountKind>,
    pub selected: Option<String>,
    pub q: String,
    pub page: u32,
    pub per_page: u32,
}
#[derive(Clone, Debug)]
pub struct ValidatedRead(pub(crate) ReadQuery);
impl ValidatedRead {
    pub fn query(&self) -> &ReadQuery {
        &self.0
    }
}

pub fn validate(actor: &Actor, query: ReadQuery) -> Result<ValidatedRead, Failure> {
    if actor.company != query.company || !actor.company_admin {
        return Err(Failure::forbidden());
    }
    if query.page == 0 || query.page > 10_000 || ![10, 20, 50, 100].contains(&query.per_page) {
        return Err(Failure::invalid(
            "page",
            "Pilih halaman dan jumlah tampil yang sah.",
        ));
    }
    text(&query.q, 160, false, "q")?;
    let needs_id = matches!(
        query.kind,
        ReadKind::Source | ReadKind::Document | ReadKind::History | ReadKind::Request
    );
    if needs_id != query.id.is_some() {
        return Err(Failure::invalid(
            "id",
            "Identitas dokumen tidak sesuai operasi baca.",
        ));
    }
    let needs_kind = matches!(
        query.kind,
        ReadKind::Sources | ReadKind::Source | ReadKind::Documents
    );
    if needs_kind != query.document_kind.is_some() {
        return Err(Failure::invalid(
            "kind",
            "Jenis dokumen tidak sesuai operasi baca.",
        ));
    }
    if (query.kind == ReadKind::Choices) != query.account_kind.is_some() {
        return Err(Failure::invalid(
            "account_kind",
            "Jenis pilihan akun tidak sesuai.",
        ));
    }
    if query.kind != ReadKind::Choices && query.selected.is_some() {
        return Err(Failure::invalid(
            "selected",
            "Pilihan akun tidak tersedia pada operasi ini.",
        ));
    }
    if let Some(selected) = &query.selected {
        text(selected, 64, true, "selected")?;
    }
    if !matches!(
        query.kind,
        ReadKind::Choices | ReadKind::Sources | ReadKind::Documents
    ) && !query.q.is_empty()
    {
        return Err(Failure::invalid(
            "q",
            "Pencarian tidak tersedia pada operasi ini.",
        ));
    }
    if matches!(
        query.kind,
        ReadKind::Source | ReadKind::Document | ReadKind::Request
    ) && (query.page != 1 || query.per_page != 20)
    {
        return Err(Failure::invalid(
            "page",
            "Detail tunggal tidak menerima halaman tambahan.",
        ));
    }
    Ok(ValidatedRead(query))
}

#[cfg(test)]
mod tests {
    use super::*;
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
    fn list() -> ReadQuery {
        ReadQuery {
            company: id(2),
            kind: ReadKind::Documents,
            id: None,
            document_kind: Some(Kind::Invoice),
            account_kind: None,
            selected: None,
            q: String::new(),
            page: 1,
            per_page: 20,
        }
    }
    #[test]
    fn tenant_and_role_checked_before_reader() {
        let mut q = list();
        q.company = id(3);
        assert_eq!(validate(&actor(), q).unwrap_err().code, "forbidden");
        let mut a = actor();
        a.company_admin = false;
        assert!(validate(&a, list()).is_err());
    }
    #[test]
    fn only_supported_server_page_sizes_and_bounds() {
        for n in [10, 20, 50, 100] {
            let mut q = list();
            q.per_page = n;
            assert!(validate(&actor(), q).is_ok());
        }
        for n in [0, 1, 21, 101, 1000] {
            let mut q = list();
            q.per_page = n;
            assert!(validate(&actor(), q).is_err());
        }
        for n in [0, 10001] {
            let mut q = list();
            q.page = n;
            assert!(validate(&actor(), q).is_err());
        }
    }
    #[test]
    fn source_type_is_explicit_for_each_target_action() {
        for kind in [Kind::Invoice, Kind::Return, Kind::Refund] {
            let mut q = list();
            q.kind = ReadKind::Sources;
            q.document_kind = Some(kind);
            assert!(validate(&actor(), q).is_ok());
        }
        let mut q = list();
        q.document_kind = None;
        assert!(validate(&actor(), q).is_err());
    }
    #[test]
    fn detail_requires_one_id_and_no_foreign_filters() {
        let mut q = list();
        q.kind = ReadKind::Document;
        q.document_kind = None;
        assert!(validate(&actor(), q.clone()).is_err());
        q.id = Some(id(3));
        assert!(validate(&actor(), q.clone()).is_ok());
        q.q = "other".into();
        assert!(validate(&actor(), q.clone()).is_err());
        q.q.clear();
        q.page = 2;
        assert!(validate(&actor(), q).is_err());
    }
    #[test]
    fn choices_cannot_select_document_or_arbitrary_account_role() {
        let mut q = list();
        q.kind = ReadKind::Choices;
        q.document_kind = None;
        q.account_kind = Some(AccountKind::Payable);
        q.selected = Some("2100".into());
        assert!(validate(&actor(), q.clone()).is_ok());
        q.account_kind = None;
        assert!(validate(&actor(), q).is_err());
        let mut q = list();
        q.selected = Some("2100".into());
        assert!(validate(&actor(), q).is_err());
    }
    #[test]
    fn unknown_ack_lookup_is_closed_read_not_a_repost() {
        let mut q = list();
        q.kind = ReadKind::Request;
        q.document_kind = None;
        q.id = Some(id(3));
        assert!(validate(&actor(), q.clone()).is_ok());
        q.document_kind = Some(Kind::Invoice);
        assert!(validate(&actor(), q).is_err());
    }
    #[test]
    fn search_is_bounded_and_cannot_smuggle_control_characters() {
        for s in ["a".repeat(161), "a\nb".into()] {
            let mut q = list();
            q.q = s;
            assert!(validate(&actor(), q).is_err());
        }
    }
}
