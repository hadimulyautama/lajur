//! Commercial quotes and orders. These documents never post to the books.
use super::{Failure, Id, reads::Choice};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    Quotation,
    Order,
}
impl Kind {
    pub fn parse(value: &str) -> Result<Self, Failure> {
        match value {
            "penawaran" => Ok(Self::Quotation),
            "pesanan" => Ok(Self::Order),
            _ => Err(Failure::invalid("kind", "Jenis dokumen tidak tersedia.")),
        }
    }
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Quotation => "penawaran",
            Self::Order => "pesanan",
        }
    }
    /// A quote follows a decision; an order is final once saved and follows its goods.
    pub fn statuses(self) -> &'static [&'static str] {
        match self {
            Self::Quotation => &STATUSES,
            Self::Order => &ORDER_STATUSES,
        }
    }
    pub fn filter(self, value: &str) -> Result<StatusFilter, Failure> {
        if self == Self::Order && value == TO_RECEIVE {
            return Ok(StatusFilter(Some(TO_RECEIVE)));
        }
        StatusFilter::among(self.statuses(), value)
    }
}
/// A filter, not a status: every order that still waits for goods.
pub const TO_RECEIVE: &str = "perlu_diterima";
pub const ORDER_STATUSES: [&str; 4] = ["belum_diterima", "diterima_sebagian", "selesai", "dibatalkan"];
pub const STATUSES: [&str; 6] = [
    "tercatat",
    "disetujui",
    "ditolak",
    "dibatalkan",
    "dihapus",
    "dipesan",
];
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct StatusFilter(Option<&'static str>);
impl StatusFilter {
    fn among(statuses: &'static [&'static str], value: &str) -> Result<Self, Failure> {
        if value == "semua" {
            return Ok(Self(None));
        }
        statuses
            .iter()
            .find(|status| **status == value)
            .map(|status| Self(Some(status)))
            .ok_or_else(|| Failure::invalid("status", "Status dokumen tidak tersedia."))
    }
    pub fn as_str(self) -> &'static str {
        self.0.unwrap_or("semua")
    }
    pub fn accepts(self, status: &str) -> bool {
        self.0.is_none_or(|wanted| {
            wanted == status || wanted == TO_RECEIVE && matches!(status, "belum_diterima" | "diterima_sebagian")
        })
    }
}
#[derive(Clone, Debug)]
pub struct Query {
    pub company: Id,
    pub kind: Kind,
    pub q: String,
    pub status: StatusFilter,
    pub page: u32,
    pub per_page: u32,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Document {
    pub id: Id,
    pub kind: String,
    pub number: String,
    pub revision: u32,
    pub date: String,
    pub supplier: Choice,
    pub total_minor: String,
    pub tax_undetermined: bool,
    pub status: String,
}
pub type Snapshot<T = Document> = super::reads::Snapshot<T>;

/// One asset purchase appears in every stage it has reached.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AssetStage {
    Quotation,
    Order,
    Receipt,
    Invoice,
}
impl AssetStage {
    pub fn parse(value: &str) -> Result<Self, Failure> {
        match value {
            "penawaran" => Ok(Self::Quotation),
            "pemesanan" => Ok(Self::Order),
            "penerimaan" => Ok(Self::Receipt),
            "tagihan" => Ok(Self::Invoice),
            _ => Err(Failure::invalid("stage", "Tahap Pembelian tidak tersedia.")),
        }
    }
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Quotation => "penawaran",
            Self::Order => "pemesanan",
            Self::Receipt => "penerimaan",
            Self::Invoice => "tagihan",
        }
    }
    pub fn holds(self, kind: &str) -> bool {
        match self {
            Self::Quotation => kind == "penawaran",
            Self::Order => kind == "pesanan",
            Self::Receipt | Self::Invoice => ["pesanan", "pembelian"].contains(&kind),
        }
    }
    pub fn statuses(self) -> &'static [&'static str] {
        match self {
            Self::Quotation => &STATUSES,
            Self::Order => &["disetujui", "dibatalkan", "dihapus"],
            Self::Receipt => &["belum_diterima", "diterima", "penerimaan_dibatalkan", "dibatalkan", "dihapus"],
            Self::Invoice => &[
                "belum_diterima",
                "penerimaan_dibatalkan",
                "siap_ditagih",
                "belum_dibayar",
                "sebagian",
                "lunas",
                "dibatalkan",
                "dihapus",
            ],
        }
    }
    pub fn filter(self, value: &str) -> Result<StatusFilter, Failure> {
        StatusFilter::among(self.statuses(), value)
    }
}
#[derive(Clone, Debug)]
pub struct AssetQuery {
    pub company: Id,
    pub stage: AssetStage,
    pub q: String,
    pub status: StatusFilter,
    pub page: u32,
    pub per_page: u32,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct AssetDocument {
    pub id: Id,
    pub kind: String,
    pub number: String,
    pub date: String,
    pub supplier: Choice,
    pub amount_minor: String,
    pub status: String,
}

/// What was paid, allocated and still owed on one order or asset purchase.
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Payments {
    pub id: Id,
    pub scope: String,
    pub kind: String,
    pub number: String,
    pub status: String,
    pub supplier: Choice,
    pub advance_minor: String,
    pub allocated_minor: String,
    pub refunded_minor: String,
    pub advance_remaining_minor: String,
    pub invoiced: bool,
    pub gross_minor: String,
    pub paid_minor: String,
    pub payable_minor: String,
}
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct PaymentSnapshot {
    pub company_id: Id,
    pub payments: Payments,
}
