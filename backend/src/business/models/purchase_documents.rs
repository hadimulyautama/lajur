//! Commercial quotes and orders. These documents never post to the books.
use super::{
    Failure, Id,
    reads::{Choice, Page},
};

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
}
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
    pub fn parse(value: &str) -> Result<Self, Failure> {
        if value == "semua" {
            return Ok(Self(None));
        }
        STATUSES
            .into_iter()
            .find(|status| *status == value)
            .map(|status| Self(Some(status)))
            .ok_or_else(|| Failure::invalid("status", "Status dokumen tidak tersedia."))
    }
    pub fn as_str(self) -> &'static str {
        self.0.unwrap_or("semua")
    }
    pub fn accepts(self, status: &str) -> bool {
        self.0.is_none_or(|wanted| wanted == status)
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
#[derive(Clone, Debug)]
#[cfg_attr(feature = "channel", derive(serde::Serialize, serde::Deserialize))]
#[cfg_attr(feature = "channel", serde(deny_unknown_fields))]
pub struct Snapshot {
    pub company_id: Id,
    pub documents: Page<Document>,
}
